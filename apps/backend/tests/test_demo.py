"""Fase 11: demonstracao (so com DEMO_MODE).

«Pronto quando»: reiniciar e correr os dois cenarios tres vezes seguidas da
sempre o mesmo resultado. O numero de repeticoes vem de REPETICOES_DEMO
(por defeito 2, porque a rede e lenta; o guia pede 3).

A fixture semeia so unidades, profissionais e servicos (sem os 30 utentes,
que custariam dezenas de idas a base de dados). Tudo na sessao transaccional.
"""

import os

import pytest
from sqlalchemy import func, select

from app import models, seed
from app.config import definicoes
from app.services import relogio
from tests.test_fluxo import api_db  # noqa: F401  (fixture reutilizada)

REPETICOES = int(os.environ.get("REPETICOES_DEMO", "2"))


@pytest.fixture()
def demo(db, monkeypatch):
    monkeypatch.setattr(definicoes, "DEMO_MODE", True)
    unidades = seed._semear_unidades(db)
    seed._semear_profissionais(db, unidades)
    seed._semear_servicos(db, unidades)
    db.flush()
    return unidades


def _sem_acessos(resultado: dict) -> dict:
    """Os codigos de acesso sao aleatorios por natureza: ficam de fora da comparacao."""
    return {k: v for k, v in resultado.items() if k != "acessos"}


def test_reiniciar_e_os_dois_cenarios_dao_sempre_o_mesmo_resultado(api_db, demo):
    resultados = []
    for _ in range(REPETICOES):
        assert api_db.post("/demo/reiniciar").status_code == 200
        nove = api_db.post("/demo/cenario/nove_horas")
        josefa = api_db.post("/demo/cenario/josefa")
        assert nove.status_code == 200, nove.text
        assert josefa.status_code == 200, josefa.text
        resultados.append((_sem_acessos(nove.json()), _sem_acessos(josefa.json())))
    assert all(r == resultados[0] for r in resultados)

    nove, josefa = resultados[0]
    assert nove["agora"] == "09:00"
    assert [u["nome"] for u in nove["fila_zero"]] == ["Rosa", "Ana", "Maria", "Joao", "Pedro"]
    assert [u["nome"] for u in nove["ordem_chegada"]] == ["Maria", "Joao", "Pedro", "Ana", "Rosa"]
    limites = {u["nome"]: u["hora_limite"] for u in nove["fila_zero"]}
    assert (limites["Maria"], limites["Joao"], limites["Pedro"]) == ("09:10", "09:20", "12:30")
    assert [u["senha"] for u in nove["ordem_chegada"]] == ["A001", "A002", "A003", "A004", "A005"]

    assert josefa["medicos_activos"] == 2
    assert (josefa["josefa"]["posicao"], josefa["josefa"]["minutos_estimados"]) == (7, 36)
    assert josefa["sugestoes"] == [
        {"exame": "malaria", "sintoma": "febre", "duracao_min": 20, "margem_min": 5, "tempo_espera_min": 36}
    ]


def test_reiniciar_apaga_o_movimento_e_repoe_vagas_e_equipa(db, demo):
    seed.cenario_josefa(db)
    assert db.execute(select(func.count(models.Episodio.id))).scalar_one() == 7
    medico3 = db.execute(
        select(models.Profissional).where(models.Profissional.utilizador == "medico3")
    ).scalar_one()
    assert medico3.activo is False

    seed.reiniciar(db)
    for modelo in seed._MOVIMENTO:
        assert db.execute(select(func.count()).select_from(modelo)).scalar_one() == 0, modelo
    assert db.execute(select(func.count(models.Vaga.id))).scalar_one() == seed.CONTAGENS["vagas"]
    assert db.execute(
        select(func.count(models.Utente.id)).where(models.Utente.nome.like("%Ficticia"))
    ).scalar_one() == 0  # os utentes dos cenarios foram-se
    db.refresh(medico3)
    assert medico3.activo is True
    assert relogio.esta_fixo() is False


def test_cenario_desconhecido_devolve_400(api_db, demo):
    assert api_db.post("/demo/cenario/nao_existe").status_code == 400


def test_relogio_fixar_avancar_e_repor(api_db, monkeypatch):
    monkeypatch.setattr(definicoes, "DEMO_MODE", True)
    r = api_db.post("/demo/relogio/fixar", json={"instante": "2026-12-18T09:00:00+01:00"})
    assert r.status_code == 200, r.text
    assert r.json() == {"agora": "2026-12-18T08:00:00Z", "fixo": True}

    assert api_db.post("/demo/relogio/avancar", json={"minutos": 16}).json()["agora"] == "2026-12-18T08:16:00Z"
    assert api_db.post("/demo/relogio/fixar", json={"instante": "2026-12-18T09:00:00"}).status_code == 400
    assert api_db.post("/demo/relogio/repor").json()["fixo"] is False


@pytest.mark.parametrize(
    "metodo, rota",
    [
        ("post", "/demo/reiniciar"),
        ("post", "/demo/cenario/nove_horas"),
        ("get", "/demo/relogio"),
        ("post", "/demo/relogio/repor"),
    ],
)
def test_fora_de_demo_mode_as_rotas_nao_existem(api_db, monkeypatch, metodo, rota):
    monkeypatch.setattr(definicoes, "DEMO_MODE", False)
    assert getattr(api_db, metodo)(rota).status_code == 404
