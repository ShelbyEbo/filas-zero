"""Fase 10: avaliacao anonima (seccao 5.7)."""

import uuid

import pytest
from sqlalchemy import func, select

from app import models
from tests.test_fluxo import api_db, unidade  # noqa: F401  (fixtures reutilizadas)


@pytest.fixture()
def episodio(db, unidade):
    def _criar(estado="concluido") -> models.Episodio:
        utente = models.Utente(nome="Utente Ficticio Anonimo")
        db.add(utente)
        db.flush()
        ep = models.Episodio(
            utente_id=utente.id, unidade_id=unidade.id, senha="A001",
            codigo_acesso=uuid.uuid4().hex[:8].upper(), canal="web", circuito="normal",
            origem="espontaneo", estado=estado,
        )
        db.add(ep)
        db.flush()
        return ep

    return _criar


def _avaliar(api_db, codigo, nota=4, comentario="Bom atendimento"):
    return api_db.post("/avaliacoes", json={"codigo_acesso": codigo, "nota": nota, "comentario": comentario})


def test_tabela_avaliacoes_nao_tem_coluna_que_a_ligue_ao_episodio():
    colunas = {c.name for c in models.Avaliacao.__table__.columns}
    assert colunas == {"id", "unidade_id", "semana", "nota", "comentario"}
    assert not models.Avaliacao.__table__.foreign_keys - {
        fk for fk in models.Avaliacao.__table__.foreign_keys if fk.column.table.name == "unidades"
    }


def test_avaliacao_grava_so_unidade_semana_nota_e_comentario(api_db, db, unidade, episodio):
    ep = episodio()
    auditoria_antes = db.execute(select(func.count(models.Auditoria.id))).scalar_one()

    r = _avaliar(api_db, ep.codigo_acesso.lower())
    assert r.status_code == 201, r.text
    assert r.json() == {"registada": True, "semana": "2026-W51"}  # sem id da avaliacao

    linha = db.execute(
        select(models.Avaliacao).where(models.Avaliacao.unidade_id == unidade.id)
    ).scalar_one()
    assert (linha.semana, linha.nota, linha.comentario) == ("2026-W51", 4, "Bom atendimento")
    db.refresh(ep)
    assert ep.avaliacao_pedida is True
    # De proposito, nada na auditoria: desfaria o anonimato.
    assert db.execute(select(func.count(models.Auditoria.id))).scalar_one() == auditoria_antes


def test_o_mesmo_codigo_nao_avalia_duas_vezes(api_db, db, unidade, episodio):
    ep = episodio()
    assert _avaliar(api_db, ep.codigo_acesso).status_code == 201
    assert _avaliar(api_db, ep.codigo_acesso, nota=1).status_code == 409
    total = db.execute(
        select(func.count(models.Avaliacao.id)).where(models.Avaliacao.unidade_id == unidade.id)
    ).scalar_one()
    assert total == 1


def test_quem_desistiu_tambem_avalia(api_db, episodio):
    assert _avaliar(api_db, episodio("desistiu").codigo_acesso).status_code == 201


@pytest.mark.parametrize("estado", ["marcado", "presente", "triado", "chamado", "em_atendimento"])
def test_so_se_avalia_depois_de_sair(api_db, episodio, estado):
    assert _avaliar(api_db, episodio(estado).codigo_acesso).status_code == 409


def test_codigo_desconhecido_e_nota_fora_da_escala(api_db, episodio):
    assert _avaliar(api_db, "NAOEXIST").status_code == 404
    assert _avaliar(api_db, episodio().codigo_acesso, nota=6).status_code == 422
