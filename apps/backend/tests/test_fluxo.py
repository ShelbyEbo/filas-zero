"""Testes do fluxo principal (fase 7), uma seccao por entrega.

7a. Pre-triagem (seccao 5.6): sem base de dados.
7b. Marcacoes: API ligada a sessao transaccional `db` (revertida no fim).
7c. Chegadas ao balcao, com a mesma API de teste.
7d. Triagem, exames, fila e atendimento, e os dois testes de ponta a ponta.
"""

import copy
import itertools
import re
import uuid as _uuid
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import timezone as _timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update as _update
from sqlalchemy import select as _select

from app import auth, models
from app.deps import obter_db
from app.enums import NivelCuidado, ResultadoPreTriagem
from app.erros import RegraNegocio
from app.main import criar_app
from app.services import relogio, sinais_perigo
from app.services import vagas as _vagas

# =============================================================================
# 7a. Pre-triagem
# =============================================================================

SINAIS = sinais_perigo.carregar_sinais()
PERGUNTAS = sinais_perigo.carregar_perguntas()


@pytest.fixture(scope="module")
def api() -> TestClient:
    return TestClient(criar_app())  # sem `with`: nao corre o arranque


def _avaliar(sinais=(), respostas=None, config_perguntas=PERGUNTAS):
    return sinais_perigo.avaliar(
        sinais_perigo=sinais,
        respostas=respostas or {},
        config_sinais=SINAIS,
        config_perguntas=config_perguntas,
    )


def _textos(avaliacao) -> str:
    return " ".join(r["texto"] for r in avaliacao.recomendacoes).lower()


def test_convulsao_devolve_urgencia(api):
    r = api.post("/pre-triagem", json={"sinais_perigo": ["convulsao"]})
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["resultado"] == "urgencia"
    assert corpo["nivel_cuidado"] == "urgencia"
    assert corpo["sinais_perigo"] == ["convulsao"]


@pytest.mark.parametrize("sinal", sinais_perigo.codigos_sinais(SINAIS))
def test_qualquer_sinal_de_perigo_devolve_urgencia(sinal):
    avaliacao = _avaliar([sinal])
    assert avaliacao.resultado == ResultadoPreTriagem.urgencia
    assert avaliacao.nivel_cuidado == NivelCuidado.urgencia


def test_sinal_de_perigo_interrompe_e_ignora_o_resto():
    avaliacao = _avaliar(["dificuldade_respirar"], {"motivo": "tosse", "duracao": "menos_3_dias"})
    assert avaliacao.resultado == ResultadoPreTriagem.urgencia
    assert avaliacao.sintomas == []


def test_febre_recomenda_teste_de_malaria_e_marcar(api):
    r = api.post(
        "/pre-triagem",
        json={"respostas": {"motivo": "febre", "duracao": "menos_3_dias", "idade": "5_a_59"}},
    )
    corpo = r.json()
    assert corpo["resultado"] == "marcar"
    assert corpo["sintomas"] == ["febre"]
    codigos = [rec["codigo"] for rec in corpo["recomendacoes"]]
    assert "teste_malaria" in codigos and "marcar" in codigos


def test_febre_recomenda_malaria_mesmo_se_a_config_se_esquecer():
    sem_rec = copy.deepcopy(PERGUNTAS)
    for opcao in sem_rec["perguntas"][0]["opcoes"]:
        opcao.pop("recomendacoes", None)
    avaliacao = _avaliar(respostas={"motivo": "febre"}, config_perguntas=sem_rec)
    assert "teste_malaria" in [r["codigo"] for r in avaliacao.recomendacoes]


def _todas_as_combinacoes():
    perguntas = PERGUNTAS["perguntas"]
    opcoes = [[o["codigo"] for o in p["opcoes"]] for p in perguntas]
    for escolha in itertools.product(*opcoes):
        yield {p["codigo"]: c for p, c in zip(perguntas, escolha)}


def test_nenhuma_combinacao_manda_ficar_em_casa():
    """Percorre todas as respostas possiveis: nunca «fique em casa», nunca sem destino."""
    vistas = 0
    for respostas in _todas_as_combinacoes():
        avaliacao = _avaliar(respostas=respostas)
        assert avaliacao.resultado == ResultadoPreTriagem.marcar
        assert avaliacao.nivel_cuidado in (NivelCuidado.hospital, NivelCuidado.posto)
        assert "casa" not in _textos(avaliacao), respostas
        if respostas["motivo"] == "febre":
            assert "teste_malaria" in [r["codigo"] for r in avaliacao.recomendacoes]
        vistas += 1
    assert vistas == 7 * 3 * 3


def test_textos_da_config_nunca_mandam_ficar_em_casa():
    assert "casa" not in " ".join(PERGUNTAS["recomendacoes"].values()).lower()


@pytest.mark.parametrize(
    "respostas, nivel",
    [
        ({"motivo": "tosse", "duracao": "menos_3_dias", "idade": "5_a_59"}, NivelCuidado.posto),
        ({"motivo": "gravidez", "duracao": "menos_3_dias", "idade": "5_a_59"}, NivelCuidado.hospital),
        ({"motivo": "febre", "duracao": "menos_3_dias", "idade": "menos_5"}, NivelCuidado.hospital),
        ({"motivo": "dor", "duracao": "mais_7_dias", "idade": "5_a_59"}, NivelCuidado.hospital),
        ({"motivo": "diarreia", "duracao": "3_a_7_dias", "idade": "60_ou_mais"}, NivelCuidado.hospital),
    ],
)
def test_nivel_de_cuidado(respostas, nivel):
    assert _avaliar(respostas=respostas).nivel_cuidado == nivel


def test_sinal_desconhecido_devolve_400(api):
    r = api.post("/pre-triagem", json={"sinais_perigo": ["nao_existe"]})
    assert r.status_code == 400
    assert r.json()["erro"] == "regra_negocio"


def test_opcao_desconhecida_e_recusada():
    with pytest.raises(RegraNegocio):
        _avaliar(respostas={"motivo": "nao_existe"})


def test_textos_cabem_num_ecra_ussd():
    """Cada sinal e opcao cabe com folga nos 160 caracteres de um ecra USSD."""
    textos = [s["texto"] for s in SINAIS["sinais"]]
    for p in PERGUNTAS["perguntas"]:
        textos.append(p["texto"])
        textos.extend(o["texto"] for o in p["opcoes"])
    assert max(len(t) for t in textos) <= 40


# =============================================================================
# 7b. Marcacoes
# =============================================================================

DIA = _date(2026, 12, 18)  # o dia do relogio fixo (09:00 UTC)


@pytest.fixture()
def api_db(db) -> TestClient:
    """API ligada a sessao transaccional do teste (tudo revertido no fim)."""
    app = criar_app()

    def _db_de_teste():
        yield db

    app.dependency_overrides[obter_db] = _db_de_teste
    return TestClient(app)


@pytest.fixture()
def unidade(db):
    """Unidade de teste num municipio proprio, com servico e vagas as 10:00 e 11:00."""
    u = models.Unidade(
        nome=f"Teste fluxo {_uuid.uuid4().hex[:8]}",
        municipio=f"Municipio {_uuid.uuid4().hex[:6]}",
        nivel=2,
    )
    db.add(u)
    db.flush()
    db.add(
        models.Servico(
            unidade_id=u.id,
            especialidade="clinica_geral",
            circuito="normal",
            documentos_necessarios=["bi"],
            duracao_media_min=12,
        )
    )
    _vagas.gerar_vagas(db, u, "clinica_geral", DIA, [10, 11], 10)
    return u


def _vagas_marcacao(db, unidade):
    return _vagas.listar_livres(db, unidade_ids=[unidade.id], tipo="marcacao")


def _marcar(api_db, vaga_id, documento="00999999LA999"):
    return api_db.post(
        "/marcacoes",
        json={
            "vaga_id": vaga_id,
            "utente": {
                "nome": "Josefa Ficticia",
                "telefone": "+244 923 000 111",
                "tipo_documento": "bi",
                "numero_documento": documento,
            },
            "canal": "web",
        },
    )


def test_get_vagas_por_municipio_so_mostra_marcacao_livre(api_db, db, unidade):
    r = api_db.get("/vagas", params={"municipio": unidade.municipio, "especialidade": "clinica_geral"})
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert len(corpo) == 12  # 6 de marcacao por hora, 10:00 e 11:00
    assert {v["unidade_id"] for v in corpo} == {unidade.id}


def test_marcar_devolve_senha_e_codigo_de_acesso(api_db, db, unidade):
    vaga = _vagas_marcacao(db, unidade)[0]
    r = _marcar(api_db, vaga.id)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["senha"] == "A001"
    assert re.fullmatch(r"[A-Z2-9]{8}", corpo["codigo_acesso"])
    assert corpo["estado"] == "marcado"
    assert corpo["documentos_necessarios"] == ["bi"]

    db.refresh(vaga)
    assert vaga.estado == "reservada"

    # Documento e telefone guardados cifrados, nunca em claro.
    ep = db.get(models.Episodio, corpo["episodio_id"])
    utente = db.get(models.Utente, ep.utente_id)
    assert "00999999LA999" not in (utente.numero_documento_cifrado or "")
    assert "923000111" not in (utente.telefone_cifrado or "")
    assert utente.numero_documento_hash is not None


def test_segunda_marcacao_do_dia_tem_a_senha_seguinte_e_reutiliza_o_utente(api_db, db, unidade):
    v1, v2 = _vagas_marcacao(db, unidade)[:2]
    a = _marcar(api_db, v1.id).json()
    b = _marcar(api_db, v2.id, documento="00 999999-la999").json()  # mesmo documento, outra escrita
    assert (a["senha"], b["senha"]) == ("A001", "A002")
    ep_a, ep_b = db.get(models.Episodio, a["episodio_id"]), db.get(models.Episodio, b["episodio_id"])
    assert ep_a.utente_id == ep_b.utente_id


def test_marcar_vaga_ja_reservada_devolve_409_com_alternativas(api_db, db, unidade):
    vaga = _vagas_marcacao(db, unidade)[0]
    _marcar(api_db, vaga.id)
    r = _marcar(api_db, vaga.id, documento="00888888LA888")
    assert r.status_code == 409
    assert len(r.json()["detalhe"]["alternativas"]) == 3


def test_remarcar_liberta_a_vaga_antiga(api_db, db, unidade):
    antiga, nova = _vagas_marcacao(db, unidade)[:2]
    marcacao = _marcar(api_db, antiga.id).json()

    r = api_db.post(
        f"/marcacoes/{marcacao['episodio_id']}/remarcar",
        json={"codigo_acesso": marcacao["codigo_acesso"], "vaga_id": nova.id},
    )
    assert r.status_code == 200, r.text
    assert r.json()["vaga_id"] == nova.id
    assert r.json()["senha"] == marcacao["senha"]  # mesmo dia: a senha mantem-se

    db.refresh(antiga)
    db.refresh(nova)
    assert antiga.estado == "libertada"
    assert nova.estado == "reservada"


def test_cancelar_exige_o_codigo_e_liberta_a_vaga(api_db, db, unidade):
    vaga = _vagas_marcacao(db, unidade)[0]
    marcacao = _marcar(api_db, vaga.id).json()
    url = f"/marcacoes/{marcacao['episodio_id']}/cancelar"

    assert api_db.post(url, json={"codigo_acesso": "ERRADO23"}).status_code == 404

    r = api_db.post(url, json={"codigo_acesso": marcacao["codigo_acesso"].lower()})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "cancelado"
    db.refresh(vaga)
    assert vaga.estado == "libertada"

    # Cancelar outra vez e uma transicao invalida.
    assert api_db.post(url, json={"codigo_acesso": marcacao["codigo_acesso"]}).status_code == 409

    accoes = db.execute(
        _select(models.Auditoria.accao).where(
            models.Auditoria.entidade_id == marcacao["episodio_id"],
            models.Auditoria.entidade == "episodio",
        )
    ).scalars().all()
    assert accoes == ["marcar", "transicao"]


# =============================================================================
# 7c. Chegadas
# =============================================================================


def _token(papel: str, unidade_id: int) -> dict:
    prof = SimpleNamespace(id=999, papel=papel, unidade_id=unidade_id)
    token, _ = auth.criar_token(prof)
    return {"Authorization": f"Bearer {token}"}


def _chegada(api_db, unidade, papel="balcao", **corpo):
    return api_db.post("/chegadas", json=corpo, headers=_token(papel, unidade.id))


MANUAL = {"nome": "Pedro Ficticio", "tipo_documento": "bi", "numero_documento": "00777777LA777"}


def test_chegada_sem_marcacao_e_sem_vaga_entra_como_excedente(api_db, db, unidade):
    # A unidade de teste so tem vagas as 10:00 e 11:00; o relogio esta nas 09:00.
    r = _chegada(api_db, unidade, modo="manual", utente=MANUAL)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["excedente"] is True
    assert corpo["estado"] == "presente"  # o espontaneo nasce presente
    assert corpo["origem"] == "espontaneo"
    assert corpo["senha"] == "A001"
    assert re.fullmatch(r"[A-Z2-9]{8}", corpo["codigo_acesso"])  # para entregar ao utente
    assert db.get(models.Episodio, corpo["episodio_id"]).vaga_id is None


def test_chegada_sem_marcacao_ocupa_vaga_espontanea_da_hora(api_db, db, unidade):
    _vagas.gerar_vagas(db, unidade, "clinica_geral", DIA, [9], 10)
    corpo = _chegada(api_db, unidade, modo="manual", utente=MANUAL).json()
    assert corpo["excedente"] is False
    vaga = db.get(models.Vaga, db.get(models.Episodio, corpo["episodio_id"]).vaga_id)
    assert (vaga.tipo, vaga.estado) == ("espontanea", "ocupada")


def test_chegada_por_senha_confirma_a_marcacao(api_db, db, unidade):
    vaga = _vagas_marcacao(db, unidade)[0]
    marcacao = _marcar(api_db, vaga.id).json()

    r = _chegada(api_db, unidade, modo="senha", senha=marcacao["senha"].lower())
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["episodio_id"] == marcacao["episodio_id"]
    assert (corpo["estado"], corpo["origem"], corpo["excedente"]) == ("presente", "marcado", False)
    assert corpo["codigo_acesso"] is None  # o utente ja o tem desde a marcacao
    assert corpo["hora_chegada"].startswith("2026-12-18T09:00")
    db.refresh(vaga)
    assert vaga.estado == "ocupada"


def test_chegada_por_documento_encontra_a_marcacao_de_hoje(api_db, db, unidade):
    vaga = _vagas_marcacao(db, unidade)[0]
    marcacao = _marcar(api_db, vaga.id, documento="00555555LA555").json()
    corpo = _chegada(api_db, unidade, modo="documento", numero_documento="00555555la555").json()
    assert corpo["episodio_id"] == marcacao["episodio_id"]
    assert corpo["estado"] == "presente"


def test_documento_sem_registo_devolve_404(api_db, unidade):
    r = _chegada(api_db, unidade, modo="documento", numero_documento="00000000XX000")
    assert r.status_code == 404


def test_senha_inexistente_devolve_404(api_db, unidade):
    assert _chegada(api_db, unidade, modo="senha", senha="A999").status_code == 404


def test_modo_sem_o_campo_que_exige_devolve_422(api_db, unidade):
    assert _chegada(api_db, unidade, modo="senha").status_code == 422


def test_idoso_detectado_pela_idade_e_grupo_escolhido_pelo_balcao(api_db, unidade):
    idoso = {**MANUAL, "numero_documento": "00666666LA666", "data_nascimento": "1950-05-01"}
    assert _chegada(api_db, unidade, modo="manual", utente=idoso).json()["grupo_prioritario"] == "idoso"

    gravida = {**MANUAL, "numero_documento": "00444444LA444", "data_nascimento": "1995-05-01"}
    corpo = _chegada(
        api_db, unidade, modo="manual", utente=gravida, grupo_prioritario="gravida"
    ).json()
    assert corpo["grupo_prioritario"] == "gravida"


def test_circuito_rapido_nao_consome_vaga_e_tem_senha_r(api_db, unidade):
    corpo = _chegada(api_db, unidade, modo="manual", utente=MANUAL, circuito="rapido").json()
    assert (corpo["circuito"], corpo["senha"], corpo["excedente"]) == ("rapido", "R001", False)


def test_utente_ja_na_fila_nao_entra_duas_vezes(api_db, unidade):
    assert _chegada(api_db, unidade, modo="manual", utente=MANUAL).status_code == 201
    assert _chegada(api_db, unidade, modo="manual", utente=MANUAL).status_code == 409


def test_so_o_balcao_regista_chegadas(api_db, unidade):
    r = _chegada(api_db, unidade, papel="enfermeiro", modo="manual", utente=MANUAL)
    assert r.status_code == 403
    assert api_db.post("/chegadas", json={"modo": "manual", "utente": MANUAL}).status_code == 401


# =============================================================================
# 7d. Triagem, exames, fila e atendimento
# =============================================================================


def _hora(h, m):
    return _datetime(2026, 12, 18, h, m, tzinfo=_timezone.utc)


@pytest.fixture()
def equipa(db, unidade):
    """Um medico (consultorio C1) e um enfermeiro reais: as triagens e os
    atendimentos tem chave estrangeira para profissionais."""
    medico = models.Profissional(
        unidade_id=unidade.id, nome="Medico Ficticio", utilizador=f"med_{_uuid.uuid4().hex[:8]}",
        palavra_passe_hash="x", papel="medico", consultorio="C1", activo=True,
    )
    enfermeiro = models.Profissional(
        unidade_id=unidade.id, nome="Enfermeiro Ficticio", utilizador=f"enf_{_uuid.uuid4().hex[:8]}",
        palavra_passe_hash="x", papel="enfermeiro", activo=True,
    )
    db.add_all([medico, enfermeiro])
    db.flush()

    def cab(p):
        token, _ = auth.criar_token(p)
        return {"Authorization": f"Bearer {token}"}

    return SimpleNamespace(
        medico=cab(medico),
        enfermeiro=cab(enfermeiro),
        balcao=_token("balcao", unidade.id),
        direccao=_token("direccao", unidade.id),
    )


def _chegar(api_db, equipa, nome, documento, hora=None, **extra):
    if hora is not None:
        relogio.fixar(hora)
    r = api_db.post(
        "/chegadas",
        json={
            "modo": "manual",
            "utente": {"nome": nome, "tipo_documento": "bi", "numero_documento": documento},
            **extra,
        },
        headers=equipa.balcao,
    )
    assert r.status_code == 201, r.text
    return r.json()


def _triar(api_db, equipa, episodio_id, prioridade, **extra):
    r = api_db.post(
        f"/episodios/{episodio_id}/triagem",
        json={"prioridade": prioridade, **extra},
        headers=equipa.enfermeiro,
    )
    assert r.status_code == 200, r.text
    return r.json()


def _fila(api_db, equipa, unidade):
    r = api_db.get(f"/unidades/{unidade.id}/fila", headers=equipa.medico)
    assert r.status_code == 200, r.text
    return r.json()


def test_ponta_a_ponta_marcar_chegar_triar_chamar_concluir(api_db, db, unidade, equipa):
    vaga = _vagas_marcacao(db, unidade)[0]
    marcacao = _marcar(api_db, vaga.id).json()

    chegada = api_db.post(
        "/chegadas", json={"modo": "senha", "senha": marcacao["senha"]}, headers=equipa.balcao
    ).json()
    assert chegada["estado"] == "presente"
    assert [i["episodio_id"] for i in _fila(api_db, equipa, unidade)["triagem"]] == [chegada["episodio_id"]]

    triagem = _triar(api_db, equipa, chegada["episodio_id"], "amarelo", temperatura=37.0)
    assert (triagem["estado"], triagem["posicao"]) == ("triado", 1)
    assert triagem["minutos_estimados"] == 0  # ninguem a frente

    relogio.fixar(_hora(10, 5))
    chamada = api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico)
    assert chamada.status_code == 200, chamada.text
    assert chamada.json()["episodio_id"] == marcacao["episodio_id"]
    assert chamada.json()["consultorio"] == "C1"  # o do medico, por defeito
    assert chamada.json()["hora_chamada"].startswith("2026-12-18T10:05")

    # A pagina do utente ve o consultorio, mas nunca o nome.
    acesso = api_db.get(f"/episodios/acesso/{marcacao['codigo_acesso']}").json()
    assert (acesso["estado"], acesso["consultorio"]) == ("chamado", "C1")
    assert "nome" not in acesso

    relogio.fixar(_hora(10, 7))
    url = f"/episodios/{marcacao['episodio_id']}"
    assert api_db.post(f"{url}/iniciar", headers=equipa.medico).json()["estado"] == "em_atendimento"
    relogio.fixar(_hora(10, 19))
    r = api_db.post(f"{url}/concluir", json={"motivo_confirmado": "consulta_geral"}, headers=equipa.medico)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "concluido"

    atendimento = db.execute(
        _select(models.Atendimento).where(models.Atendimento.episodio_id == marcacao["episodio_id"])
    ).scalar_one()
    assert (atendimento.inicio, atendimento.fim) == (_hora(10, 7), _hora(10, 19))
    assert atendimento.motivo_confirmado == "consulta_geral"
    estados = db.execute(
        _select(models.Auditoria.detalhe).where(
            models.Auditoria.entidade_id == marcacao["episodio_id"],
            models.Auditoria.accao == "transicao",
        ).order_by(models.Auditoria.id)
    ).scalars().all()
    assert [d["para"] for d in estados] == ["presente", "triado", "chamado", "em_atendimento", "concluido"]


def test_cenario_das_nove_horas_pela_api(api_db, unidade, equipa):
    """Seccao 5.1: Rosa, Ana, Maria, Joao, Pedro -> ordem 1 a 5."""
    chegadas = [
        ("Maria", _hora(7, 10), "verde"),
        ("Joao", _hora(8, 20), "amarelo"),
        ("Pedro", _hora(8, 30), "azul"),
        ("Ana", _hora(8, 58), "laranja"),
        ("Rosa", _hora(8, 59), "vermelho"),
    ]
    ids = {}
    for i, (nome, hora, _) in enumerate(chegadas):
        ids[nome] = _chegar(api_db, equipa, f"{nome} Ficticia", f"0011111{i}LA00{i}", hora)["episodio_id"]
    relogio.fixar(_hora(9, 0))
    for nome, _, cor in chegadas:
        _triar(api_db, equipa, ids[nome], cor)

    fila = _fila(api_db, equipa, unidade)["normal"]
    por_id = {v: k for k, v in ids.items()}
    assert [por_id[i["episodio_id"]] for i in fila] == ["Rosa", "Ana", "Maria", "Joao", "Pedro"]
    limites = {por_id[i["episodio_id"]]: i["hora_limite"][11:16] for i in fila}
    assert (limites["Maria"], limites["Joao"], limites["Pedro"]) == ("09:10", "09:20", "12:30")

    chamada = api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico).json()
    assert chamada["episodio_id"] == ids["Rosa"]


def test_josefa_triagem_sugere_teste_de_malaria(api_db, db, unidade, equipa):
    """3 pessoas a frente x 12 min / 1 medico = 36 min >= 20 + 5: sugere."""
    for i, minuto in enumerate((0, 1, 2)):
        ep = _chegar(api_db, equipa, f"Utente {i}", f"0022222{i}LA00{i}", _hora(8, minuto))
        relogio.fixar(_hora(9, 0))
        _triar(api_db, equipa, ep["episodio_id"], "amarelo")
    josefa = _chegar(api_db, equipa, "Josefa Ficticia", "00333333LA333", _hora(8, 30))
    relogio.fixar(_hora(9, 0))

    triagem = _triar(
        api_db, equipa, josefa["episodio_id"], "amarelo", temperatura=38.6, sintomas=["febre"]
    )
    assert (triagem["posicao"], triagem["minutos_estimados"]) == (4, 36)
    assert [s["exame"] for s in triagem["sugestoes"]] == ["malaria"]

    # O enfermeiro decide pedir; o pedido regista que veio de uma sugestao.
    exame = api_db.post(
        "/exames",
        json={"episodio_id": josefa["episodio_id"], "tipo": "malaria", "sugerido_pelo_sistema": True},
        headers=equipa.enfermeiro,
    )
    assert exame.status_code == 201, exame.text
    assert exame.json()["estado"] == "pedido"

    # Com o exame ja pedido, a reavaliacao nao volta a sugerir.
    assert _triar(api_db, equipa, josefa["episodio_id"], "amarelo", sintomas=["febre"])["sugestoes"] == []

    r = api_db.post(
        f"/exames/{exame.json()['id']}/resultado", json={"resultado": "negativo"}, headers=equipa.enfermeiro
    )
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "pronto"
    assert r.json()["resultado_em"].startswith("2026-12-18T09:00")


def test_reavaliacao_regista_prioridade_anterior_e_nova(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Carla Ficticia", "00444444LA444")
    _triar(api_db, equipa, ep["episodio_id"], "amarelo")
    assert _triar(api_db, equipa, ep["episodio_id"], "laranja")["prioridade"] == "laranja"
    detalhe = db.execute(
        _select(models.Auditoria.detalhe).where(models.Auditoria.accao == "mudar_prioridade")
        .order_by(models.Auditoria.id.desc())
    ).scalars().first()
    assert detalhe == {"prioridade_anterior": "amarelo", "prioridade_nova": "laranja"}


def test_vermelho_espontaneo_nao_consome_vaga(api_db, db, unidade, equipa):
    _vagas.gerar_vagas(db, unidade, "clinica_geral", DIA, [9], 10)
    ep = _chegar(api_db, equipa, "Rosa Ficticia", "00555555LA555")
    vaga_id = db.get(models.Episodio, ep["episodio_id"]).vaga_id
    assert vaga_id is not None

    _triar(api_db, equipa, ep["episodio_id"], "vermelho")
    episodio = db.get(models.Episodio, ep["episodio_id"])
    db.refresh(episodio)
    assert episodio.vaga_id is None
    assert db.get(models.Vaga, vaga_id).estado == "libertada"


def test_concluir_exige_motivo_da_lista_e_atendimento_iniciado(api_db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Rui Ficticio", "00666666LA666")
    _triar(api_db, equipa, ep["episodio_id"], "verde")
    api_db.post("/fila/chamar-proximo", json={"consultorio": "C2"}, headers=equipa.medico)
    url = f"/episodios/{ep['episodio_id']}/concluir"

    assert api_db.post(url, json={"motivo_confirmado": "consulta_geral"}, headers=equipa.medico).status_code == 409
    api_db.post(f"/episodios/{ep['episodio_id']}/iniciar", headers=equipa.medico)
    assert api_db.post(url, json={"motivo_confirmado": "nao_existe"}, headers=equipa.medico).status_code == 400


def test_desistir_balcao_sim_medico_nao(api_db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Sara Ficticia", "00777777LA777")
    url = f"/episodios/{ep['episodio_id']}/desistir"
    assert api_db.post(url, headers=equipa.medico).status_code == 403
    r = api_db.post(url, headers=equipa.balcao)
    assert r.status_code == 200 and r.json()["estado"] == "desistiu"
    assert _fila(api_db, equipa, unidade)["triagem"] == []


def test_chamar_com_fila_vazia_devolve_204(api_db, unidade, equipa):
    assert api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico).status_code == 204


def test_so_se_ve_e_mexe_na_propria_unidade(api_db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Tiago Ficticio", "00888888LA888")
    fora = _token("enfermeiro", unidade.id + 10_000)
    assert api_db.get(f"/unidades/{unidade.id}/fila", headers=_token("medico", unidade.id + 10_000)).status_code == 403
    r = api_db.post(f"/episodios/{ep['episodio_id']}/triagem", json={"prioridade": "verde"}, headers=fora)
    assert r.status_code == 404


def test_acesso_com_codigo_desconhecido_devolve_404(api_db):
    assert api_db.get("/episodios/acesso/NAOEXIST").status_code == 404



def esconder_vagas_ja_existentes(db):
    """Dentro do teste (que e revertido), da como ocupadas as vagas que ja estavam
    na base, como as do seed: a conversa procura vagas em todas as unidades.
    Chamar antes de criar a unidade de teste."""
    db.execute(_update(models.Vaga).values(estado="ocupada"))
    db.flush()
