"""Fase 13 (opcional): perfis por nivel, previsao da procura e painel por municipio."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app import models
from app.services import perfis, previsao, relogio
from tests.test_fluxo import (  # noqa: F401  (fixtures)
    _chegar,
    _hora,
    _triar,
    api_db,
    equipa,
    unidade,
)


def _unidade(nivel, modulos=None):
    return models.Unidade(nome="X", municipio="Y", nivel=nivel, modulos=modulos)


# --- Perfis -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "nivel, esperado",
    [
        (1, {"marcacao": True, "exames": False, "dar_tempo": False}),
        (2, {"marcacao": True, "exames": True, "dar_tempo": True}),
        (3, {"marcacao": True, "exames": True, "dar_tempo": True}),
        (9, {"marcacao": True, "exames": True, "dar_tempo": True}),  # desconhecido: nivel 2
    ],
)
def test_modulos_por_nivel(nivel, esperado):
    assert perfis.modulos(_unidade(nivel)) == esperado


def test_a_unidade_sobrepoe_o_perfil_e_sem_exames_nao_ha_dar_tempo():
    assert perfis.modulos(_unidade(1, {"exames": True}))["exames"] is True
    assert perfis.modulos(_unidade(1, {"exames": True}))["dar_tempo"] is False  # o nivel 1 nao o tem
    assert perfis.modulos(_unidade(2, {"exames": False}))["dar_tempo"] is False


def _josefa(api_db, equipa):
    """O cenario de test_fluxo: 36 min de espera e febre, que no nivel 2 sugere malaria."""
    for i, minuto in enumerate((0, 1, 2)):
        ep = _chegar(api_db, equipa, f"Utente {i}", f"0131313{i}LA00{i}", _hora(8, minuto))
        relogio.fixar(_hora(9, 0))
        _triar(api_db, equipa, ep["episodio_id"], "amarelo")
    josefa = _chegar(api_db, equipa, "Josefa Ficticia", "01333333LA333", _hora(8, 30))
    relogio.fixar(_hora(9, 0))
    return josefa


def test_posto_sem_laboratorio_nao_sugere_nem_pede_exames(api_db, db, unidade, equipa):
    unidade.nivel = 1
    db.flush()
    josefa = _josefa(api_db, equipa)
    triagem = _triar(api_db, equipa, josefa["episodio_id"], "amarelo", temperatura=38.6, sintomas=["febre"])
    assert triagem["sugestoes"] == []

    r = api_db.post("/exames", json={"episodio_id": josefa["episodio_id"], "tipo": "malaria"}, headers=equipa.enfermeiro)
    assert r.status_code == 400
    assert r.json()["detalhe"] == {"modulo": "exames", "nivel": 1}

    corpo = api_db.get(f"/unidades/{unidade.id}").json()
    assert corpo["nivel_nome"] == "Posto de saude" and corpo["modulos"]["exames"] is False


def test_unidade_sem_marcacao_nao_mostra_vagas(api_db, db, unidade):
    antes = api_db.get("/vagas", params={"municipio": unidade.municipio}).json()
    assert antes, "a unidade de teste tem vagas de marcacao"
    unidade.modulos = {"marcacao": False}
    db.flush()
    assert api_db.get("/vagas", params={"municipio": unidade.municipio}).json() == []


# --- Previsao -----------------------------------------------------------------------------


def _episodio_em(db, unidade, utente, quando):
    db.add(
        models.Episodio(
            utente_id=utente.id, unidade_id=unidade.id, senha="Z001", codigo_acesso=f"p{quando:%m%d%H%M}x",
            estado="concluido", origem="espontaneo", circuito="normal", canal="balcao", hora_chegada=quando,
        )
    )


def test_previsao_e_a_media_do_mesmo_dia_da_semana(db, unidade):
    utente = models.Utente(nome="Ficticio", tipo_documento="nenhum")
    db.add(utente)
    db.flush()
    dia = date(2026, 12, 18)  # sexta
    luanda = timezone(timedelta(hours=1))
    # Semana -1: 3 chegadas as 08h e 1 as 10h. Semana -2: 1 as 08h. Uma quinta: nao conta.
    for semana, hora, n in [(1, 8, 3), (1, 10, 1), (2, 8, 1)]:
        d = dia - timedelta(weeks=semana)
        for i in range(n):
            _episodio_em(db, unidade, utente, datetime(d.year, d.month, d.day, hora, i, tzinfo=luanda))
    quinta = dia - timedelta(days=1)
    _episodio_em(db, unidade, utente, datetime(quinta.year, quinta.month, quinta.day, 8, 0, tzinfo=luanda))
    db.flush()

    p = previsao.procura(db, unidade.id, dia)
    # So ha historia desde ha 2 semanas: a media divide por 2, nao por 8.
    assert p["dia_semana"] == "sexta" and p["semanas_usadas"] == 2
    assert p["chegadas_por_hora"] == {"08": 2.0, "10": 0.5}
    assert (p["hora_pico"], p["total_previsto"]) == ("08", 2.5)


def test_previsao_sem_historia_e_rota_so_da_propria_unidade(api_db, db, unidade, equipa):
    r = api_db.get(f"/painel/{unidade.id}/previsao", headers=equipa.direccao)
    assert r.status_code == 200, r.text
    assert r.json()["chegadas_por_hora"] == {} and r.json()["total_previsto"] == 0
    assert r.json()["semanas_usadas"] == 0
    assert api_db.get(f"/painel/{unidade.id + 999}/previsao", headers=equipa.direccao).status_code == 403
    assert api_db.get(f"/painel/{unidade.id}/previsao", headers=equipa.medico).status_code == 403


# --- Painel por municipio ---------------------------------------------------------------------


def test_painel_por_municipio_so_com_totais(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "01400000LA001", hora=_hora(9, 0))
    _triar(api_db, equipa, ep["episodio_id"], "verde")
    api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico)
    api_db.post(f"/episodios/{ep['episodio_id']}/iniciar", headers=equipa.medico)
    api_db.post(f"/episodios/{ep['episodio_id']}/concluir", json={"motivo_confirmado": "consulta_geral"}, headers=equipa.medico)

    r = api_db.get("/painel/municipios", headers=equipa.direccao)
    assert r.status_code == 200, r.text
    m = next(x for x in r.json()["municipios"] if x["municipio"] == unidade.municipio)
    assert (m["chegadas"], m["concluidos"], m["dentro_do_tempo_alvo_pct"]) == (1, 1, 100.0)
    assert m["unidades"] == [{"id": unidade.id, "nome": unidade.nome, "nivel": 2}]
    # 1 caso: o total do motivo esconde-se (menos de 5 pode identificar alguem).
    assert m["por_motivo"] == [{"motivo": "consulta_geral", "municipio": unidade.municipio, "total": None, "oculto": True}]
    assert "Ana" not in r.text
    assert api_db.get("/painel/municipios", headers=equipa.medico).status_code == 403
