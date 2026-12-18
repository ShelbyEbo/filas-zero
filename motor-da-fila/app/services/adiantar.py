"""Decide se dá tempo de fazer um teste antes da consulta."""

from datetime import datetime, timedelta

DURACAO_TESTE = 20  # minutos, valor de exemplo a validar com a unidade
MARGEM = 5


def da_tempo(minutos_ate_consulta: int, duracao: int = DURACAO_TESTE, margem: int = MARGEM) -> bool:
    return minutos_ate_consulta >= duracao + margem


def sugerir_teste_malaria(cor: str, tem_febre: bool, minutos_ate_consulta: int) -> bool:
    """Só sugere. O enfermeiro pede e o médico autoriza."""
    if cor in ("vermelho", "laranja"):
        return False  # vão directos ao médico
    return tem_febre and da_tempo(minutos_ate_consulta)


def autorizar_ate(hora_prevista: datetime, duracao: int = DURACAO_TESTE, margem: int = MARGEM) -> datetime:
    """Última hora a que o médico pode autorizar sem atrasar a consulta."""
    return hora_prevista - timedelta(minutes=duracao + margem)
