"""Fase 10: painel da direccao.

Um dia inteiro construido directamente nos modelos, com horas conhecidas
(UTC; Luanda = UTC+1). Relogio fixo as 09:00 UTC. Valores esperados calculados
a mao, episodio a episodio:

  ep  cor       chegada triagem chamada inicio fim    cons. motivo / estado
  e1  amarelo   07:00   07:10   07:40   07:45  07:55  C1    consulta_geral (limite 08:00: dentro)
  e2  amarelo   07:05   07:20   08:30   08:32  08:40  C1    consulta_geral (limite 08:05: fora)
  e3  laranja   07:30   07:32   07:40   07:41  07:50  C2    consulta_geral (8 min <= 10: dentro)
  e4  verde     08:00   08:10   08:20   08:21  08:30  C2    consulta_geral
  e5  vermelho  08:05   08:06   08:07   08:08  08:20  C2    consulta_geral
  e6  verde     08:10   08:15   08:25   08:30  08:35  C1    febre_malaria (1 caso: escondido)
  e7  marcado para 08:00, nunca chegou                      faltou
  e8  -         08:15   -                                   desistiu
  e9  verde     08:40   08:45   (a espera)                  triado
"""

import uuid
from datetime import datetime, timezone

import pytest

from app import models
from app.services import painel
from tests.test_fluxo import _token, api_db, unidade  # noqa: F401  (fixtures reutilizadas)


def _t(h, m):
    return datetime(2026, 12, 18, h, m, tzinfo=timezone.utc)


@pytest.fixture()
def dia_completo(db, unidade):
    medico = models.Profissional(
        unidade_id=unidade.id, nome="Medico Ficticio", utilizador=f"med_{uuid.uuid4().hex[:8]}",
        palavra_passe_hash="x", papel="medico", activo=True,
    )
    enfermeiro = models.Profissional(
        unidade_id=unidade.id, nome="Enfermeiro Ficticio", utilizador=f"enf_{uuid.uuid4().hex[:8]}",
        palavra_passe_hash="x", papel="enfermeiro", activo=True,
    )
    utente = models.Utente(nome="Utente Ficticio Painel")
    db.add_all([medico, enfermeiro, utente])
    db.flush()

    def ep(estado, chegada=None, marcada=None, origem="espontaneo", chamada=None):
        e = models.Episodio(
            utente_id=utente.id, unidade_id=unidade.id, senha="A000",
            codigo_acesso=uuid.uuid4().hex[:8].upper(), canal="balcao", circuito="normal",
            origem=origem, estado=estado, hora_chegada=chegada, hora_marcada=marcada,
            hora_chamada=chamada,
        )
        db.add(e)
        return e

    linhas = [
        ("amarelo", (7, 0), (7, 10), (7, 40), (7, 45), (7, 55), "C1", "consulta_geral"),
        ("amarelo", (7, 5), (7, 20), (8, 30), (8, 32), (8, 40), "C1", "consulta_geral"),
        ("laranja", (7, 30), (7, 32), (7, 40), (7, 41), (7, 50), "C2", "consulta_geral"),
        ("verde", (8, 0), (8, 10), (8, 20), (8, 21), (8, 30), "C2", "consulta_geral"),
        ("vermelho", (8, 5), (8, 6), (8, 7), (8, 8), (8, 20), "C2", "consulta_geral"),
        ("verde", (8, 10), (8, 15), (8, 25), (8, 30), (8, 35), "C1", "febre_malaria"),
    ]
    feitos = []
    for cor, cheg, tri, cham, ini, fim, cons, motivo in linhas:
        feitos.append((ep("concluido", _t(*cheg), chamada=_t(*cham)), cor, tri, ini, fim, cons, motivo))
    ep("faltou", marcada=_t(8, 0), origem="marcado")
    ep("desistiu", _t(8, 15))
    espera = ep("triado", _t(8, 40))
    db.flush()

    for e, cor, tri, ini, fim, cons, motivo in feitos:
        db.add(models.Triagem(episodio_id=e.id, prioridade=cor, enfermeiro_id=enfermeiro.id, criada_em=_t(*tri)))
        db.add(models.Atendimento(
            episodio_id=e.id, medico_id=medico.id, consultorio=cons,
            inicio=_t(*ini), fim=_t(*fim), motivo_confirmado=motivo,
        ))
    db.add(models.Triagem(episodio_id=espera.id, prioridade="verde", enfermeiro_id=enfermeiro.id, criada_em=_t(8, 45)))
    db.add_all([
        models.Avaliacao(unidade_id=unidade.id, semana="2026-W51", nota=4),
        models.Avaliacao(unidade_id=unidade.id, semana="2026-W51", nota=5),
        models.Avaliacao(unidade_id=unidade.id, semana="2026-W50", nota=1),  # outra semana
    ])
    db.flush()
    return unidade


def test_indicadores_do_dia(db, dia_completo):
    p = painel.indicadores(db, dia_completo)

    assert (p["dia"], p["semana"]) == ("2026-12-18", "2026-W51")
    assert (p["chegadas"], p["concluidos"], p["faltas"], p["desistencias"]) == (8, 6, 1, 1)
    assert p["espera_media_triagem_min"] == 6.9  # 48 / 7
    assert p["espera_media_medico_min"] == 28.7  # 172 / 6
    assert p["espera_por_sector_min"] == {"recepcao": 6.9, "triagem": 21.5, "consultorio": 2.5}
    assert p["satisfacao"] == {"media": 4.5, "avaliacoes": 2}
    assert p["chegadas_por_hora"] == {"08": 3, "09": 5}  # horas de Luanda
    assert p["hora_pico"] == "09"


def test_atendidos_dentro_do_tempo_alvo_por_cor(db, dia_completo):
    alvo = painel.indicadores(db, dia_completo)["dentro_do_tempo_alvo"]
    assert alvo["amarelo"] == {"chamados": 2, "dentro": 1, "percentagem": 50.0}
    assert alvo["laranja"] == {"chamados": 1, "dentro": 1, "percentagem": 100.0}
    assert alvo["verde"] == {"chamados": 2, "dentro": 2, "percentagem": 100.0}
    assert alvo["vermelho"] == {"chamados": 1, "dentro": None, "percentagem": None}
    assert alvo["azul"] == {"chamados": 0, "dentro": 0, "percentagem": None}


def test_alertas_de_consultorio_parado_e_maior_espera(db, dia_completo):
    alertas = painel.indicadores(db, dia_completo)["alertas"]
    # C2 sem movimento desde as 08:30 (30 min) com gente na fila; C1 mexeu as 08:40.
    assert {"tipo": "consultorio_parado", "consultorio": "C2", "minutos": 30} in alertas
    assert not any(a["tipo"] == "consultorio_parado" and a["consultorio"] == "C1" for a in alertas)
    # Espera chamada -> inicio: C1 (5+2+5)/3 = 4.0; C2 (1+1+1)/3 = 1.0.
    assert {"tipo": "maior_espera", "consultorio": "C1", "minutos": 4.0} in alertas


def test_painel_esconde_totais_abaixo_de_5(db, dia_completo):
    por_motivo = {m["motivo"]: m for m in painel.indicadores(db, dia_completo)["por_motivo"]}
    assert por_motivo["consulta_geral"]["total"] == 5
    assert por_motivo["consulta_geral"]["oculto"] is False
    assert por_motivo["febre_malaria"]["total"] is None  # 1 caso: escondido
    assert por_motivo["febre_malaria"]["oculto"] is True
    assert por_motivo["febre_malaria"]["municipio"] == dia_completo.municipio


def test_unidade_sem_movimento_da_um_painel_coerente(db, unidade):
    p = painel.indicadores(db, unidade)
    assert (p["chegadas"], p["concluidos"], p["faltas"]) == (0, 0, 0)
    assert p["espera_media_medico_min"] is None
    assert p["alertas"] == [] and p["por_motivo"] == [] and p["hora_pico"] is None


def test_so_a_direccao_da_propria_unidade_ve_o_painel(api_db, unidade):
    url = f"/painel/{unidade.id}"
    r = api_db.get(url, headers=_token("direccao", unidade.id))
    assert r.status_code == 200, r.text
    assert r.json()["unidade_id"] == unidade.id
    assert api_db.get(url, headers=_token("medico", unidade.id)).status_code == 403
    assert api_db.get(url, headers=_token("direccao", unidade.id + 10_000)).status_code == 403
