"""Testes do relogio (funcao pura, sem base de dados)."""

from datetime import datetime, timedelta, timezone

from app.services import relogio
from tests.conftest import HORA_REFERENCIA


def test_agora_devolve_utc_com_fuso():
    agora = relogio.agora()
    assert agora.tzinfo is not None
    assert agora.utcoffset() == timedelta(0)


def test_fixar_fixa_o_instante():
    alvo = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
    relogio.fixar(alvo)
    assert relogio.agora() == alvo
    assert relogio.esta_fixo()


def test_fixar_sem_fuso_assume_utc():
    relogio.fixar(datetime(2026, 1, 2, 3, 4))  # naive
    assert relogio.agora() == datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)


def test_avancar_soma_minutos():
    relogio.fixar(HORA_REFERENCIA)
    nova = relogio.avancar(16)
    assert nova == HORA_REFERENCIA + timedelta(minutes=16)
    assert relogio.agora() == HORA_REFERENCIA + timedelta(minutes=16)


def test_avancar_acumula():
    relogio.fixar(HORA_REFERENCIA)
    relogio.avancar(10)
    relogio.avancar(5)
    assert relogio.agora() == HORA_REFERENCIA + timedelta(minutes=15)


def test_repor_volta_a_hora_real():
    relogio.fixar(HORA_REFERENCIA)
    relogio.repor()
    assert not relogio.esta_fixo()
    # A hora real nao e a de referencia (2026-12-18 09:00).
    assert abs((relogio.agora() - HORA_REFERENCIA).total_seconds()) > 1
