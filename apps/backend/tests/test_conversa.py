"""Fase 12: conversa.py pelo simulador (o mesmo motor do USSD e do WhatsApp)."""

import pytest
from sqlalchemy import func, select

from app import models
from app.config import definicoes
from app.services import conversa, mensagens, sinais_perigo
from tests.test_fluxo import api_db, esconder_vagas_ja_existentes, unidade  # noqa: F401  (fixtures reutilizadas)


@pytest.fixture(autouse=True)
def _so_as_vagas_do_teste(request):
    """As vagas do seed (ou de uma demonstracao) nao entram nestes testes."""
    if "db" in request.fixturenames or "api_db" in request.fixturenames:
        esconder_vagas_ja_existentes(request.getfixturevalue("db"))

TELEFONE = "923456789"


@pytest.fixture(autouse=True)
def _simulador(monkeypatch):
    monkeypatch.setattr(definicoes, "CANAL_MODO", "simulador")
    mensagens.caixa_saida.clear()
    yield
    mensagens.caixa_saida.clear()


def _falar(api_db, texto=None, canal="whatsapp", quem=TELEFONE):
    r = api_db.post("/simulador/mensagem", json={"canal": canal, "identificador": quem, "texto": texto})
    assert r.status_code == 200, r.text
    return r.json()


def _passar_sinais(api_db, ecra, **kw):
    """Responde "0 Nenhum destes" a todas as paginas de sinais de perigo."""
    while ecra["texto"].endswith("Tem algum destes sinais?"):
        ecra = _falar(api_db, "0", **kw)
    return ecra


def _ate_ao_nome(api_db, **kw):
    ecra = _passar_sinais(api_db, _falar(api_db, **kw), **kw)
    assert ecra["texto"] == "Qual e o motivo principal?"
    ecra = _falar(api_db, "1", **kw)  # febre
    assert ecra["texto"] == "Ha quanto tempo?"
    ecra = _falar(api_db, "1", **kw)  # menos de 3 dias
    ecra = _falar(api_db, "2", **kw)  # 5 a 59 anos
    assert ecra["texto"] == "Escolha a unidade:"
    ecra = _falar(api_db, "1", **kw)
    assert ecra["texto"] == "Escolha a hora:"
    ecra = _falar(api_db, "1", **kw)
    assert ecra["texto_livre"] is True
    return ecra


# --- Ecras -------------------------------------------------------------------------------


def test_todos_os_ecras_cabem_em_160_caracteres_com_aviso():
    pedacos = [("Tem algum destes sinais?", [(s["texto"], "x") for s in sinais_perigo.carregar_sinais()["sinais"]])]
    pedacos += [
        (p["texto"], [(o["texto"], "x") for o in p["opcoes"]])
        for p in sinais_perigo.carregar_perguntas()["perguntas"]
    ]
    for titulo, itens in pedacos:
        paginas = conversa._paginar(titulo, itens, [("0", "Nenhum destes", "n")])
        assert sum(len(p[1]) for p in paginas) >= len(itens)  # nenhuma opcao se perde
        for opcoes, _ in paginas:
            ecra = conversa.Ecra(texto="Opcao invalida. " + titulo, opcoes=opcoes)
            assert len("CON " + ecra.desenhar()) <= 160, ecra.desenhar()


def test_todos_os_sinais_aparecem_nas_paginas(api_db):
    vistos, ecra = [], _falar(api_db)
    while ecra["texto"].endswith("Tem algum destes sinais?"):
        vistos += [o["rotulo"] for o in ecra["opcoes"] if o["tecla"] != "0"]
        ecra = _falar(api_db, "0")
    assert vistos == [s["texto"] for s in sinais_perigo.carregar_sinais()["sinais"]]


# --- Percursos -------------------------------------------------------------------------------


def test_fluxo_completo_marca_e_notifica(api_db, db, unidade):
    _ate_ao_nome(api_db)
    ecra = _falar(api_db, "Josefa Ficticia")
    assert ecra["texto"].startswith("Confirma Josefa Ficticia em ")
    ecra = _falar(api_db, "1")
    assert ecra["fim"] is True
    assert "Senha A001" in ecra["texto"] and "Codigo " in ecra["texto"]

    ep = db.get(models.Episodio, ecra["episodio_id"])
    assert (ep.estado, ep.canal, ep.unidade_id) == ("marcado", "whatsapp", unidade.id)
    utente = db.get(models.Utente, ep.utente_id)
    assert TELEFONE not in (utente.telefone_cifrado or "")  # cifrado

    # Confirmacao e documentos (o servico de teste pede o BI), em modo simulador.
    tipos = db.execute(
        select(models.Notificacao.tipo, models.Notificacao.estado).where(models.Notificacao.episodio_id == ep.id)
    ).all()
    assert sorted(tipos) == [("confirmacao", "enviada"), ("documentos", "enviada")]
    assert [e.texto for e in mensagens.caixa_saida][-1] == "Fila Zero: leve bi."

    # A conversa acabou; a sessao nao guarda o nome nem o telefone.
    sessao = db.execute(select(models.SessaoCanal).where(models.SessaoCanal.canal == "sim_whatsapp")).scalar_one()
    assert "Josefa" not in str(sessao.dados) and TELEFONE not in str(sessao.dados)


def test_sinal_de_perigo_termina_a_conversa(api_db, db):
    antes = db.execute(select(func.count(models.Episodio.id))).scalar_one()
    ecra = _falar(api_db)
    assert ecra["opcoes"][0]["rotulo"] == "Convulsoes (ataques)"
    ecra = _falar(api_db, "1")
    assert ecra["fim"] is True
    assert ecra["texto"].startswith("URGENCIA.")
    assert ecra["ussd"].startswith("END ")
    assert db.execute(select(func.count(models.Episodio.id))).scalar_one() == antes  # nada marcado


def test_opcao_invalida_repete_o_ecra(api_db):
    primeiro = _falar(api_db)
    ecra = _falar(api_db, "7")
    assert ecra["texto"] == "Opcao invalida. " + primeiro["texto"]
    assert ecra["opcoes"] == primeiro["opcoes"]


def test_menu_recomeca_e_nao_confirmar_volta_as_horas(api_db, unidade):
    _ate_ao_nome(api_db)
    _falar(api_db, "Rui Ficticio")
    ecra = _falar(api_db, "2")  # nao confirma
    assert ecra["texto"] == "Escolha outra hora. Escolha a hora:"
    assert _falar(api_db, "menu")["texto"] == "Tem algum destes sinais?"


def test_sem_vagas_nunca_recusa(api_db):
    ecra = _passar_sinais(api_db, _falar(api_db))
    for _ in range(3):
        ecra = _falar(api_db, "1")
    assert ecra["fim"] is True
    assert "ninguem e recusado" in ecra["texto"]


def test_simulador_desligado_em_modo_real(api_db, monkeypatch):
    monkeypatch.setattr(definicoes, "CANAL_MODO", "real")
    r = api_db.post("/simulador/mensagem", json={"canal": "ussd", "identificador": "1", "texto": None})
    assert r.status_code == 404
