"""Vagas e marcacoes (publico): listar vagas, marcar, cancelar e remarcar.

Cancelar e remarcar exigem o `codigo_acesso` do proprio utente. O router so
valida, chama o servico, faz commit e responde.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models
from app.deps import obter_db
from app.schemas import (
    PedidoCancelar,
    PedidoMarcacao,
    PedidoRemarcar,
    RespostaMarcacao,
    VagaLivre,
)
from app.services import episodios, vagas

router = APIRouter(tags=["marcacoes"])


def _resposta(db: Session, ep: models.Episodio) -> RespostaMarcacao:
    servico = db.get(models.Servico, ep.servico_id) if ep.servico_id else None
    return RespostaMarcacao(
        episodio_id=ep.id,
        senha=ep.senha,
        codigo_acesso=ep.codigo_acesso,
        estado=ep.estado,
        unidade_id=ep.unidade_id,
        vaga_id=ep.vaga_id,
        hora_marcada=ep.hora_marcada,
        documentos_necessarios=(servico.documentos_necessarios or []) if servico else [],
    )


@router.get("/vagas", response_model=list[VagaLivre])
def listar_vagas(
    especialidade: str | None = Query(default=None, max_length=80),
    municipio: str | None = Query(default=None, max_length=120),
    db: Session = Depends(obter_db),
) -> list[VagaLivre]:
    return [
        VagaLivre(
            id=v.id,
            unidade_id=u.id,
            unidade_nome=u.nome,
            municipio=u.municipio,
            especialidade=v.especialidade,
            inicio=v.inicio,
        )
        for v, u in vagas.listar_para_marcacao(
            db, especialidade=especialidade, municipio=municipio
        )
    ]


@router.post("/marcacoes", response_model=RespostaMarcacao, status_code=201)
def marcar(pedido: PedidoMarcacao, db: Session = Depends(obter_db)) -> RespostaMarcacao:
    utente = episodios.obter_ou_criar_utente(db, **pedido.utente.model_dump())
    ep = episodios.marcar(db, vaga_id=pedido.vaga_id, utente=utente, canal=pedido.canal)
    db.commit()
    return _resposta(db, ep)


@router.post("/marcacoes/{episodio_id}/cancelar", response_model=RespostaMarcacao)
def cancelar(
    episodio_id: int, pedido: PedidoCancelar, db: Session = Depends(obter_db)
) -> RespostaMarcacao:
    ep = episodios.obter_por_codigo(db, episodio_id, pedido.codigo_acesso)
    episodios.cancelar(db, ep)
    db.commit()
    return _resposta(db, ep)


@router.post("/marcacoes/{episodio_id}/remarcar", response_model=RespostaMarcacao)
def remarcar(
    episodio_id: int, pedido: PedidoRemarcar, db: Session = Depends(obter_db)
) -> RespostaMarcacao:
    ep = episodios.obter_por_codigo(db, episodio_id, pedido.codigo_acesso)
    episodios.remarcar(db, ep, pedido.vaga_id)
    db.commit()
    return _resposta(db, ep)
