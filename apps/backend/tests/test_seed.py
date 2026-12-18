"""Fase 2: create_all + seed correm duas vezes sem erro e com as contagens certas.

Corre numa transacao isolada (revertida no fim), por isso nao deixa dados
permanentes na base de dados. Ignorado se nao houver DATABASE_URL.
"""

from app import seed


def test_seed_idempotente_e_contagens(db):
    # Primeira passagem.
    seed.semear(db)
    db.flush()
    contagens_1 = seed.contar(db)
    assert contagens_1 == seed.CONTAGENS

    # Segunda passagem: nao duplica nada.
    seed.semear(db)
    db.flush()
    contagens_2 = seed.contar(db)
    assert contagens_2 == seed.CONTAGENS


def test_vagas_60_40(db):
    from sqlalchemy import func, select

    from app import models
    from app.enums import TipoVaga

    seed.semear(db)
    db.flush()

    def conta(tipo):
        return db.execute(
            select(func.count())
            .select_from(models.Vaga)
            .where(models.Vaga.tipo == tipo.value)
        ).scalar_one()

    # 40 vagas = 24 marcacao (6/h x 4h) + 16 espontanea (4/h x 4h).
    assert conta(TipoVaga.marcacao) == 24
    assert conta(TipoVaga.espontanea) == 16
