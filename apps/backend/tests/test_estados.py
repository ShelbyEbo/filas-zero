"""Maquina de estados do episodio (seccao 5.5).

A tabela de transicoes testa-se sem base de dados, contra todos os pares de
estados. `transitar` (que audita) testa-se com a sessao transaccional `db`.
"""

import re
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

from app import models
from app.enums import Circuito, EstadoEpisodio, Origem
from app.erros import TransicaoInvalida
from app.services import episodios

E = EstadoEpisodio

# A tabela da seccao 5.5, escrita outra vez aqui de proposito (nao importada).
ESPERADO = {
    E.marcado: {E.presente, E.faltou, E.cancelado},
    E.presente: {E.triado, E.desistiu},
    E.triado: {E.chamado, E.desistiu},
    E.chamado: {E.em_atendimento, E.desistiu},
    E.em_atendimento: {E.concluido},
}


@pytest.mark.parametrize("circuito", list(Circuito))
def test_todos_os_pares_de_estados(circuito):
    for de in E:
        esperado = set(ESPERADO.get(de, set()))
        if circuito == Circuito.rapido and de == E.presente:
            esperado.add(E.chamado)
        for para in E:
            permitido = para in episodios.transicoes_permitidas(de, circuito)
            assert permitido == (para in esperado), (circuito.value, de.value, para.value)


def test_estados_finais_nao_saem():
    for final in (E.concluido, E.faltou, E.desistiu, E.cancelado):
        assert episodios.transicoes_permitidas(final, Circuito.normal) == frozenset()


def test_so_episodios_py_altera_o_estado_de_um_episodio():
    """Nenhum outro ficheiro de app/ atribui `<episodio>.estado = ...`."""
    raiz = Path(__file__).resolve().parents[1] / "app"
    padrao = re.compile(r"\b(ep|episodio|episodios?_?\w*)\.estado\s*=(?!=)")
    culpados = [
        str(p.relative_to(raiz))
        for p in raiz.rglob("*.py")
        if p.name != "episodios.py" or p.parent.name != "services"
        if padrao.search(p.read_text(encoding="utf-8"))
    ]
    assert culpados == []


# --- transitar, com base de dados ------------------------------------------------------


@pytest.fixture()
def episodio(db):
    def _criar(estado=E.presente, circuito=Circuito.normal) -> models.Episodio:
        u = models.Unidade(nome=f"Teste estados {uuid.uuid4().hex[:8]}", municipio="Teste", nivel=2)
        ut = models.Utente(nome="Utente Ficticio Estados")
        db.add_all([u, ut])
        db.flush()
        ep = models.Episodio(
            utente_id=ut.id,
            unidade_id=u.id,
            senha="A001",
            codigo_acesso=uuid.uuid4().hex[:8].upper(),
            canal="balcao",
            circuito=circuito.value,
            origem=Origem.espontaneo.value,
            estado=estado.value,
        )
        db.add(ep)
        db.flush()
        return ep

    return _criar


def test_percurso_completo_e_auditado(db, episodio):
    ep = episodio(E.presente)
    for novo in (E.triado, E.chamado, E.em_atendimento, E.concluido):
        episodios.transitar(db, ep, novo, utilizador_id=None)
    assert ep.estado == E.concluido.value

    linhas = db.execute(
        select(models.Auditoria)
        .where(models.Auditoria.entidade == "episodio", models.Auditoria.entidade_id == ep.id)
        .order_by(models.Auditoria.id)
    ).scalars().all()
    assert [(l.detalhe["de"], l.detalhe["para"]) for l in linhas] == [
        ("presente", "triado"),
        ("triado", "chamado"),
        ("chamado", "em_atendimento"),
        ("em_atendimento", "concluido"),
    ]


def test_transicao_invalida_devolve_409_e_nao_muda_nada(db, episodio):
    ep = episodio(E.presente)
    with pytest.raises(TransicaoInvalida) as exc:
        episodios.transitar(db, ep, E.concluido)
    assert exc.value.estado_http == 409
    assert ep.estado == E.presente.value
    assert db.execute(
        select(models.Auditoria).where(models.Auditoria.entidade_id == ep.id)
    ).first() is None


def test_circuito_rapido_passa_de_presente_a_chamado(db, episodio):
    rapido = episodio(E.presente, Circuito.rapido)
    episodios.transitar(db, rapido, E.chamado)
    assert rapido.estado == E.chamado.value

    normal = episodio(E.presente, Circuito.normal)
    with pytest.raises(TransicaoInvalida):
        episodios.transitar(db, normal, E.chamado)
