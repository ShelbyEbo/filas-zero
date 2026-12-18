"""Dependencias FastAPI: sessao da base de dados e exigir_papel.

    @router.post("/chegadas")
    def chegada(..., quem: Sessao = Depends(exigir_papel(Papel.balcao))): ...

Sem token ou token invalido/expirado -> 401. Papel errado -> 403.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth import Sessao, ler_token
from app.database import sessao as obter_db  # noqa: F401  (reexportado para os routers)
from app.enums import Papel
from app.erros import NaoAutorizado, PapelProibido

_portador = HTTPBearer(auto_error=False)


def sessao_actual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(_portador),
) -> Sessao:
    """Quem fez o pedido, a partir do cabecalho Authorization: Bearer <jwt>."""
    if credenciais is None or not credenciais.credentials:
        raise NaoAutorizado("falta o token")
    return ler_token(credenciais.credentials)


def exigir_papel(*papeis: Papel) -> Callable[..., Sessao]:
    """Dependencia que so deixa passar os papeis indicados."""
    permitidos = frozenset(Papel(p) for p in papeis)

    def _verificar(quem: Sessao = Depends(sessao_actual)) -> Sessao:
        if quem.papel not in permitidos:
            raise PapelProibido("papel sem acesso a esta rota")
        return quem

    return _verificar


@contextmanager
def sessao_fora_do_pedido(app) -> Iterator[Session]:
    """Sessao curta para trabalho fora de um pedido HTTP (WebSocket, tarefas
    em segundo plano). Respeita app.dependency_overrides (testes)."""
    fabrica = app.dependency_overrides.get(obter_db, obter_db)
    gerador = fabrica()
    db = next(gerador)
    try:
        yield db
    finally:
        gerador.close()
