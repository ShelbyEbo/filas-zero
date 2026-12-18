"""Ligacao ao PostgreSQL (Supabase) via SQLAlchemy 2.0.

Sem Alembic: as tabelas criam-se com create_all no arranque (ver main.py).
O engine cria-se preguicosamente: importar este modulo nunca liga a base
de dados, o que permite os testes puros correrem sem DATABASE_URL.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import definicoes
from app.erros import RegraNegocio


class Base(DeclarativeBase):
    """Base declarativa de todos os modelos."""


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def _normalizar_url(url: str) -> str:
    """Garante o driver psycopg (v3) no esquema da URL."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


def configurar_engine(url: str | None = None) -> Engine:
    """Cria (uma vez) o engine e a fabrica de sessoes."""
    global _engine, _SessionLocal
    url = url or definicoes.DATABASE_URL
    if not url:
        raise RegraNegocio("DATABASE_URL nao definido")
    if _engine is None:
        _engine = create_engine(
            _normalizar_url(url),
            pool_pre_ping=True,
            future=True,
            # Sem isto o libpq tenta negociar GSSAPI com o pooler do
            # Supabase e a ligacao fica pendurada indefinidamente.
            connect_args={"gssencmode": "disable", "connect_timeout": 15},
            # Os erros de SQL nao mostram os valores (nomes, por exemplo) nos logs.
            hide_parameters=True,
        )
        _SessionLocal = sessionmaker(
            bind=_engine, autoflush=False, expire_on_commit=False, future=True
        )
    return _engine


def obter_engine() -> Engine:
    if _engine is None:
        return configurar_engine()
    return _engine


def criar_tabelas() -> None:
    """create_all idempotente. Importa models para registar as tabelas."""
    from app import models  # noqa: F401  (regista as tabelas na Base)

    Base.metadata.create_all(bind=obter_engine())


def sessao() -> Iterator[Session]:
    """Dependencia FastAPI: abre e fecha uma sessao por pedido."""
    if _SessionLocal is None:
        configurar_engine()
    assert _SessionLocal is not None
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _repor_para_testes() -> None:
    """Usado pelo conftest para forcar reconfiguracao do engine."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
