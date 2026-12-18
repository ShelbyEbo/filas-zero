"""Vagas: quota 60/40, reserva com bloqueio de linha e concorrencia (seccao 5.4).

Os testes simples usam a sessao transaccional `db` (revertida no fim). O teste
de concorrencia precisa de duas ligacoes reais, por isso grava uma unidade de
teste propria e apaga-a no fim.

O numero de repeticoes do teste de concorrencia vem de
REPETICOES_CONCORRENCIA (por defeito 3; o «pronto quando» da fase 5 pede 20).
"""

import os
import threading
import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import models
from app.enums import EstadoVaga, TipoVaga
from app.erros import ConflitoVaga
from app.services import vagas

DIA = date(2026, 12, 18)  # o mesmo dia do relogio fixo (09:00 UTC)
ESPECIALIDADE = "clinica_geral"
REPETICOES = int(os.environ.get("REPETICOES_CONCORRENCIA", "3"))


def _unidade(db) -> models.Unidade:
    u = models.Unidade(nome=f"Teste vagas {uuid.uuid4().hex[:8]}", municipio="Teste", nivel=2)
    db.add(u)
    db.flush()
    return u


# --- Quota 60/40 -----------------------------------------------------------


def test_distribuir_10_vagas_da_6_e_4():
    assert vagas.distribuir(10, 0.60) == (6, 4)


def test_gerar_10_vagas_por_hora_da_6_marcacao_e_4_espontanea(db):
    u = _unidade(db)
    criadas = vagas.gerar_vagas(db, u, ESPECIALIDADE, DIA, [10], 10)
    tipos = [v.tipo for v in criadas]
    assert tipos.count(TipoVaga.marcacao.value) == 6
    assert tipos.count(TipoVaga.espontanea.value) == 4


# --- Reserva, conflito e libertacao ------------------------------------------


def test_reserva_ocupada_devolve_conflito_com_tres_alternativas(db):
    u = _unidade(db)
    criadas = vagas.gerar_vagas(db, u, ESPECIALIDADE, DIA, [10, 11], 10)
    primeira = criadas[0]
    vagas.reservar(db, primeira.id, TipoVaga.marcacao)

    with pytest.raises(ConflitoVaga) as exc:
        vagas.reservar(db, primeira.id, TipoVaga.marcacao)

    alternativas = exc.value.detalhe["alternativas"]
    assert exc.value.estado_http == 409
    assert len(alternativas) == 3
    assert all(a["tipo"] == TipoVaga.marcacao.value for a in alternativas)
    assert primeira.id not in [a["id"] for a in alternativas]


def test_vaga_libertada_fica_utilizavel_por_qualquer_tipo(db):
    u = _unidade(db)
    criadas = vagas.gerar_vagas(db, u, ESPECIALIDADE, DIA, [10], 10)
    marcacao = next(v for v in criadas if v.tipo == TipoVaga.marcacao.value)

    # Uma vaga livre de marcacao nao serve a uma chegada espontanea...
    vagas.reservar(db, marcacao.id, TipoVaga.marcacao)
    vagas.libertar(db, marcacao.id)
    assert marcacao.estado == EstadoVaga.libertada.value

    # ...mas depois de libertada serve a qualquer tipo.
    vagas.reservar(db, marcacao.id, TipoVaga.espontanea)
    assert marcacao.estado == EstadoVaga.reservada.value


def test_vaga_livre_de_outro_tipo_nao_se_reserva(db):
    u = _unidade(db)
    criadas = vagas.gerar_vagas(db, u, ESPECIALIDADE, DIA, [10], 10)
    marcacao = next(v for v in criadas if v.tipo == TipoVaga.marcacao.value)
    with pytest.raises(ConflitoVaga):
        vagas.reservar(db, marcacao.id, TipoVaga.espontanea)


def test_chegada_espontanea_ocupa_vaga_da_hora_ou_devolve_none(db):
    u = _unidade(db)
    vagas.gerar_vagas(db, u, ESPECIALIDADE, DIA, [9], 10)  # 4 espontaneas as 09:00
    agora = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
    ocupadas = [vagas.ocupar_espontanea(db, u.id, ESPECIALIDADE, agora) for _ in range(5)]
    assert all(v is not None for v in ocupadas[:4])
    assert all(v.tipo == TipoVaga.espontanea.value for v in ocupadas[:4])
    # Sem vaga: devolve None e quem chama regista excedente (nunca recusa).
    assert ocupadas[4] is None


# --- Concorrencia: duas ligacoes, a mesma vaga --------------------------------


@pytest.fixture()
def unidade_gravada(engine_db):
    """Unidade com vagas gravadas (commit) para ligacoes diferentes as verem.

    Cada corrida gasta uma vaga de marcacao e precisa de mais tres livres
    como alternativas: 6 por hora chega para REPETICOES + 3.
    """
    horas = range(10, 10 + -(-(REPETICOES + 3) // 6))
    with Session(engine_db) as s:
        u = _unidade(s)
        vagas.gerar_vagas(s, u, ESPECIALIDADE, DIA, horas, 10)
        s.commit()
        unidade_id = u.id
    yield unidade_id
    with Session(engine_db) as s:
        s.execute(delete(models.Vaga).where(models.Vaga.unidade_id == unidade_id))
        s.execute(delete(models.Unidade).where(models.Unidade.id == unidade_id))
        s.commit()


def _corrida(engine, vaga_id):
    """Duas threads, duas ligacoes, a reservar a mesma vaga ao mesmo tempo."""
    barreira = threading.Barrier(2)
    resultados: list[str] = []
    alternativas: list[list] = []
    falhas: list[BaseException] = []
    trinco = threading.Lock()

    def tentar():
        try:
            with Session(engine) as s:
                barreira.wait(timeout=60)
                try:
                    vagas.reservar(s, vaga_id, TipoVaga.marcacao)
                    s.commit()
                    with trinco:
                        resultados.append("ganhou")
                except ConflitoVaga as exc:
                    s.rollback()
                    with trinco:
                        resultados.append("conflito")
                        alternativas.append(exc.detalhe["alternativas"])
        except BaseException as exc:  # noqa: BLE001 - reportado no teste
            falhas.append(exc)

    threads = [threading.Thread(target=tentar) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    assert not falhas, falhas
    return sorted(resultados), alternativas


def test_duas_reservas_em_simultaneo_uma_ganha_outra_recebe_conflito(engine_db, unidade_gravada):
    with Session(engine_db) as s:
        livres = vagas.listar_livres(
            s, unidade_ids=[unidade_gravada], tipo=TipoVaga.marcacao, limite=REPETICOES
        )
        ids = [v.id for v in livres]
    assert len(ids) == REPETICOES, "vagas de marcacao insuficientes para as repeticoes"

    for vaga_id in ids:
        resultados, alternativas = _corrida(engine_db, vaga_id)
        assert resultados == ["conflito", "ganhou"]
        assert len(alternativas[0]) == 3
        assert vaga_id not in [a["id"] for a in alternativas[0]]
