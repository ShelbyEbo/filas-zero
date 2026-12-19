"""Leituras para os ecras: unidades, o dia da unidade, a ficha do episodio, a sala,
os pedidos de exame, a equipa e a configuracao da consulta.

Publico: unidades, sala (so senha e consultorio) e tipos de exame.
Hospital: so a sua unidade (outra unidade: 403, como a fila).
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import Circuito, Papel
from app.erros import PapelProibido
from app.schemas import (
    PedidoCorrigirUtente,
    PedidoNovoProfissional,
    ProfissionalResumo,
    RespostaNovoProfissional,
)
from app.services import episodios, equipa, relogio, tempo_real, vistas

router = APIRouter(tags=["vistas"])

HOSPITAL = (Papel.balcao, Papel.enfermeiro, Papel.medico, Papel.direccao)


def _da_unidade(unidade_id: int, quem: Sessao) -> None:
    if unidade_id != quem.unidade_id:
        raise PapelProibido("so a sua unidade")


# --- Publico ---------------------------------------------------------------------------


@router.get("/unidades")
def listar_unidades(db: Session = Depends(obter_db)) -> list[dict]:
    return vistas.unidades(db)


@router.get("/unidades/{unidade_id}")
def ver_unidade(unidade_id: int, db: Session = Depends(obter_db)) -> dict:
    return vistas.unidade(db, unidade_id)


@router.get("/unidades/{unidade_id}/sala")
def ver_sala(unidade_id: int, db: Session = Depends(obter_db)) -> dict:
    vistas.unidade(db, unidade_id)  # 404 se nao existir
    return vistas.sala(db, unidade_id)


@router.get("/exames/tipos")
def tipos_exame() -> list[dict]:
    return vistas.tipos_exame()


# --- Hospital --------------------------------------------------------------------------


@router.get("/unidades/{unidade_id}/dia")
def ver_dia(
    unidade_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(*HOSPITAL)),
) -> dict:
    _da_unidade(unidade_id, quem)
    return vistas.dia(db, unidade_id)


@router.get("/episodios/{episodio_id}")
def ver_episodio(
    episodio_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(*HOSPITAL)),
) -> dict:
    return vistas.detalhe(db, episodio_id, quem.unidade_id)


@router.get("/unidades/{unidade_id}/exames")
def ver_pedidos_exame(
    unidade_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico, Papel.enfermeiro, Papel.direccao)),
) -> list[dict]:
    _da_unidade(unidade_id, quem)
    return vistas.pedidos_exame(db, unidade_id)


@router.get("/config/consulta")
def config_consulta(_: Sessao = Depends(exigir_papel(*HOSPITAL))) -> dict:
    return {"motivos": vistas.motivos(), "destinos": vistas.destinos()}


@router.get("/chegadas/procurar")
def procurar_chegada(
    q: str,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.balcao)),
) -> list[dict]:
    return vistas.procurar_chegada(db, quem.unidade_id, q)


@router.get("/unidades/{unidade_id}/proxima-senha")
def proxima_senha(
    unidade_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.balcao)),
) -> dict:
    """A senha que o proximo registo sem marcacao vai receber (so le)."""
    _da_unidade(unidade_id, quem)
    return {"senha": episodios.gerar_senha(db, unidade_id, Circuito.normal, relogio.agora())}


@router.post("/episodios/{episodio_id}/utente")
def corrigir_utente(
    episodio_id: int,
    pedido: PedidoCorrigirUtente,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.balcao)),
) -> dict:
    """O balcao corrige os dados do utente (e o grupo prioritario) deste episodio."""
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.corrigir_utente(
        db,
        ep,
        **pedido.utente.model_dump(),
        grupo=pedido.grupo_prioritario,
        utilizador_id=quem.utilizador_id,
        papel=quem.papel,
    )
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return vistas.detalhe(db, ep.id, quem.unidade_id)


# --- Direccao: a equipa ------------------------------------------------------------------


class PedidoEstadoProfissional(BaseModel):
    activo: bool


@router.get("/unidades/{unidade_id}/profissionais")
def ver_profissionais(
    unidade_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> list[dict]:
    _da_unidade(unidade_id, quem)
    return vistas.profissionais(db, unidade_id)


@router.post("/profissionais/{profissional_id}/estado")
def mudar_estado_profissional(
    profissional_id: int,
    pedido: PedidoEstadoProfissional,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> dict:
    """Activo ou nao: muda o numero de medicos e, com ele, as horas previstas.

    Quem fica inactivo deixa de poder entrar (a sessao aberta dura ate expirar).
    """
    prof = equipa.mudar_activo(
        db,
        profissional_id=profissional_id,
        activo=pedido.activo,
        unidade_id=quem.unidade_id,
        director_id=quem.utilizador_id,
    )
    db.commit()
    tempo_real.fila_actualizada(db, prof.unidade_id)
    return next(p for p in vistas.profissionais(db, prof.unidade_id) if p["id"] == prof.id)


@router.post("/profissionais", response_model=RespostaNovoProfissional, status_code=201)
def cadastrar_medico(
    pedido: PedidoNovoProfissional,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> RespostaNovoProfissional:
    """Cadastra um medico na unidade de quem pede, ja activo (conta para a previsao)."""
    prof, palavra_passe = equipa.criar_medico(
        db,
        unidade_id=quem.unidade_id,
        nome=pedido.nome,
        especialidade=pedido.especialidade,
        consultorio=pedido.consultorio,
        director_id=quem.utilizador_id,
    )
    db.commit()
    tempo_real.fila_actualizada(db, prof.unidade_id)
    return RespostaNovoProfissional(
        profissional=ProfissionalResumo(
            id=prof.id,
            nome=prof.nome,
            papel=prof.papel,
            unidade_id=prof.unidade_id,
            especialidade=prof.especialidade,
            consultorio=prof.consultorio,
            activo=prof.activo,
        ),
        utilizador=prof.utilizador,
        palavra_passe_temporaria=palavra_passe,
    )
