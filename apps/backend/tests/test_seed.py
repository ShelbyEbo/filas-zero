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


def test_historico_do_seed_alimenta_a_previsao_e_nao_toca_em_hoje(db, monkeypatch):
    from datetime import date

    from sqlalchemy import func, select

    from app import models
    from app.config import definicoes
    from app.services import episodios, painel, previsao

    from app.services import relogio
    from tests.conftest import HORA_REFERENCIA

    # Comeca sem movimento nenhum (a base pode ja ter historico gravado; o teste e revertido).
    seed.reiniciar(db)
    relogio.fixar(HORA_REFERENCIA)
    monkeypatch.setattr(definicoes, "SEED_HISTORICO_SEMANAS", 2)
    seed.semear(db)
    maianga = db.execute(select(models.Unidade).where(models.Unidade.nivel == 2)).scalar_one()
    n = db.execute(select(func.count(models.Episodio.id)).where(models.Episodio.unidade_id == maianga.id)).scalar_one()
    assert n > 0
    seed.semear(db)  # idempotente: nao duplica
    assert db.execute(select(func.count(models.Episodio.id)).where(models.Episodio.unidade_id == maianga.id)).scalar_one() == n

    hoje = date(2026, 12, 18)  # o relogio dos testes (sexta)
    p = previsao.procura(db, maianga.id, hoje)
    assert p["semanas_usadas"] == 2 and p["total_previsto"] > 0
    assert p["hora_pico"] in ("07", "08", "09")

    assert painel.indicadores(db, maianga, hoje)["chegadas"] == 0  # hoje fica limpo
    ontem = painel.indicadores(db, maianga, date(2026, 12, 17))
    assert ontem["chegadas"] > 0 and ontem["concluidos"] > 0
    assert ontem["espera_por_sector_min"]["consultorio"] is not None
    fila = episodios.fila_da_unidade(db, maianga.id)
    assert fila.normal == fila.rapido == fila.triagem == []

    # Reiniciar a demonstracao (relogio na hora real) apaga o movimento e volta a
    # criar o historico, sempre igual.
    contar = lambda: db.execute(select(func.count(models.Episodio.id)).where(models.Episodio.unidade_id == maianga.id)).scalar_one()  # noqa: E731
    seed.reiniciar(db)
    depois_1 = contar()
    seed.reiniciar(db)
    assert depois_1 == contar() > 0
