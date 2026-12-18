"""Relogio do sistema: unico sitio onde se le a hora real.

Nunca uses datetime.now() no resto do codigo (regra de ouro 6). Usa agora().
Permite fixar e avancar o tempo para testes e para a demonstracao.
Datas sempre em UTC com fuso; a apresentacao em Africa/Luanda faz-se na borda.
"""

from datetime import datetime, timedelta, timezone

# Estado interno do relogio simulado. None = usar a hora real.
_fixo: datetime | None = None


def agora() -> datetime:
    """Devolve a hora actual (UTC, timezone-aware).

    Se o relogio estiver fixado, devolve o valor fixado (mais avancos).
    """
    if _fixo is not None:
        return _fixo
    return datetime.now(timezone.utc)


def fixar(dt: datetime) -> None:
    """Fixa o relogio num instante. Garante que fica em UTC timezone-aware."""
    global _fixo
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    _fixo = dt


def avancar(minutos: float) -> datetime:
    """Avanca o relogio fixado em N minutos e devolve a nova hora.

    So faz sentido com o relogio fixado; se nao estiver, fixa a partir
    da hora real actual e avanca.
    """
    global _fixo
    base = agora()
    _fixo = base + timedelta(minutes=minutos)
    return _fixo


def repor() -> None:
    """Volta a usar a hora real."""
    global _fixo
    _fixo = None


def esta_fixo() -> bool:
    return _fixo is not None
