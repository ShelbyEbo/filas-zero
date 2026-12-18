"""Fase 9: tarefas em segundo plano (faltas aos 15 min, limpeza de sessoes, ciclo).

Os passos chamam-se directamente, com o relogio fixo e a sessao `db`.
"""

import asyncio
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import main as app_main
from app import models
from app.enums import TipoVaga
from app.services import episodios, relogio, tarefas, vagas
from tests.test_fluxo import _vagas_marcacao, unidade  # noqa: F401  (fixture reutilizada)


def _hora(h, m):
    return datetime(2026, 12, 18, h, m, tzinfo=timezone.utc)


@pytest.fixture()
def marcacao(db, unidade):
    """Marcacao para a vaga das 10:00 (relogio as 09:00)."""
    vaga = _vagas_marcacao(db, unidade)[0]
    utente = episodios.obter_ou_criar_utente(db, nome="Utente Ficticio Tarefas")
    ep = episodios.marcar(db, vaga_id=vaga.id, utente=utente)
    assert ep.hora_marcada == _hora(10, 0)
    return ep, vaga


# --- Faltas --------------------------------------------------------------------------


def test_14_minutos_nao_liberta_e_16_liberta(db, marcacao):
    ep, vaga = marcacao

    relogio.fixar(_hora(10, 14))
    assert tarefas.marcar_faltas(db) == []
    assert (ep.estado, vaga.estado) == ("marcado", "reservada")

    relogio.fixar(_hora(10, 15))  # exactamente na tolerancia: ainda nao
    assert tarefas.marcar_faltas(db) == []

    relogio.fixar(_hora(10, 16))
    assert tarefas.marcar_faltas(db) == [ep.id]
    db.refresh(vaga)
    assert (ep.estado, vaga.estado) == ("faltou", "libertada")

    # Segunda passagem nao repete nada.
    assert tarefas.marcar_faltas(db) == []


def test_vaga_libertada_volta_a_poder_ser_reservada_por_qualquer_tipo(db, marcacao):
    ep, vaga = marcacao
    relogio.fixar(_hora(10, 16))
    tarefas.marcar_faltas(db)

    vagas.reservar(db, vaga.id, TipoVaga.espontanea)  # era de marcacao
    assert vaga.estado == "reservada"


def test_falta_fica_na_auditoria_sem_utilizador(db, marcacao):
    ep, _ = marcacao
    relogio.fixar(_hora(10, 16))
    tarefas.marcar_faltas(db)
    linha = db.execute(
        select(models.Auditoria).where(
            models.Auditoria.entidade_id == ep.id, models.Auditoria.accao == "transicao"
        )
    ).scalar_one()
    assert linha.detalhe == {"de": "marcado", "para": "faltou"}
    assert linha.utilizador_id is None


def test_quem_ja_chegou_nao_falta(db, marcacao):
    ep, _ = marcacao
    episodios.confirmar_chegada(db, ep)
    relogio.fixar(_hora(11, 0))
    assert tarefas.marcar_faltas(db) == []
    assert ep.estado == "presente"


def test_tolerancia_vem_da_unidade(db, unidade, marcacao):
    ep, _ = marcacao
    unidade.tolerancia_falta_min = 5
    db.flush()
    relogio.fixar(_hora(10, 6))
    assert tarefas.marcar_faltas(db) == [ep.id]


# --- Sessoes de canal ------------------------------------------------------------------


def test_limpa_so_as_sessoes_paradas_ha_mais_de_24_horas(db):
    agora = relogio.agora()
    antiga = models.SessaoCanal(
        canal="ussd", identificador=f"t-{uuid.uuid4().hex}", estado="menu",
        actualizada_em=agora - timedelta(hours=25),
    )
    recente = models.SessaoCanal(
        canal="ussd", identificador=f"t-{uuid.uuid4().hex}", estado="menu",
        actualizada_em=agora - timedelta(hours=1),
    )
    db.add_all([antiga, recente])
    db.flush()

    assert tarefas.limpar_sessoes_canal(db) == 1
    restantes = db.execute(
        select(models.SessaoCanal.id).where(models.SessaoCanal.id.in_([antiga.id, recente.id]))
    ).scalars().all()
    assert restantes == [recente.id]


# --- Ciclo ----------------------------------------------------------------------------


def test_executar_ciclo_corre_os_passos(db, marcacao):
    ep, _ = marcacao
    relogio.fixar(_hora(10, 16))
    tarefas.executar_ciclo(db)
    assert ep.estado == "faltou"


def test_ciclo_nao_bloqueia_e_sobrevive_a_erros():
    chamadas = []

    def passo():
        chamadas.append(1)
        if len(chamadas) == 1:
            raise RuntimeError("falha de proposito")

    async def correr():
        inicio = time.monotonic()
        tarefa = tarefas.iniciar(intervalo=0.01, passo=passo)
        assert time.monotonic() - inicio < 0.05  # devolve logo
        await asyncio.sleep(0.2)
        await tarefas.parar(tarefa)
        assert tarefa.cancelled()

    asyncio.run(correr())
    assert len(chamadas) >= 3  # o erro da primeira volta nao parou o ciclo


def test_arranque_da_app_nao_espera_pelo_ciclo(monkeypatch):
    """Com um passo lento (2 s), a app responde logo ao /health."""
    monkeypatch.setattr(app_main.definicoes, "DATABASE_URL", "postgresql://falso")
    monkeypatch.setattr(app_main.definicoes, "DEMO_MODE", False)
    monkeypatch.setattr(app_main, "criar_tabelas", lambda: None)
    monkeypatch.setattr(tarefas, "executar_ciclo", lambda: time.sleep(2))

    inicio = time.monotonic()
    with TestClient(app_main.criar_app()) as cliente:
        assert cliente.get("/health").status_code == 200
        assert time.monotonic() - inicio < 1.5
