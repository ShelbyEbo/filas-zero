"""Configuracao comum dos testes.

- Relogio fixo por defeito num instante conhecido (2026-12-18 09:00 UTC),
  para que os testes sejam deterministas.
- Base de dados PostgreSQL de teste (nao SQLite, por causa dos bloqueios de
  linha em `SELECT ... FOR UPDATE`). Se DATABASE_URL nao estiver definido, os
  testes que pedem a base de dados sao ignorados (skip), nao falham.
"""

from datetime import datetime, timezone

import pytest

from app.config import definicoes
from app.services import relogio

# Os testes contam episodios: o seed nao cria historico, salvo onde se pede.
definicoes.SEED_HISTORICO_SEMANAS = 0

# Instante de referencia dos exemplos do guia (seccao 5.1): 09:00.
HORA_REFERENCIA = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _relogio_fixo():
    """Fixa o relogio antes de cada teste e repoe no fim."""
    relogio.fixar(HORA_REFERENCIA)
    yield
    relogio.repor()


@pytest.fixture(scope="session")
def engine_db():
    """Engine ligado a base de dados de teste; skip se nao houver DATABASE_URL."""
    if not definicoes.DATABASE_URL:
        pytest.skip("DATABASE_URL nao definido: testes de base de dados ignorados")
    from app.database import configurar_engine, criar_tabelas

    eng = configurar_engine()
    criar_tabelas()
    return eng


@pytest.fixture()
def db(engine_db):
    """Sessao transacional isolada: tudo o que o teste faz e revertido no fim."""
    from sqlalchemy.orm import Session

    conexao = engine_db.connect()
    transacao = conexao.begin()
    sessao = Session(bind=conexao, expire_on_commit=False)
    try:
        yield sessao
    finally:
        sessao.close()
        transacao.rollback()
        conexao.close()
