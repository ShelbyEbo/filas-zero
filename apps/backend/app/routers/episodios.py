"""Episodios: triagem, iniciar, concluir, desistir e acesso do utente por codigo.

Cada profissional so actua nos episodios da sua unidade (doutra unidade: 404).
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import Papel
from app.erros import NaoEncontrado
from app.schemas import (
    PedidoConcluir,
    PedidoTriagem,
    RespostaAcesso,
    RespostaEstado,
    RespostaTriagem,
    SugestaoExame,
)
from app.services import episodios, tempo_real

router = APIRouter(tags=["episodios"])


def _estado(ep: models.Episodio) -> RespostaEstado:
    return RespostaEstado(episodio_id=ep.id, senha=ep.senha, estado=ep.estado)


@router.post("/episodios/{episodio_id}/triagem", response_model=RespostaTriagem)
def triar(
    episodio_id: int,
    pedido: PedidoTriagem,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.enfermeiro)),
) -> RespostaTriagem:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    triagem, sugestoes = episodios.triar(
        db, ep, enfermeiro_id=quem.utilizador_id, **pedido.model_dump()
    )
    lugar = episodios.lugar_de(episodios.fila_da_unidade(db, ep.unidade_id), ep.id)
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    tempo_real.alerta_urgente(ep, triagem.prioridade)
    return RespostaTriagem(
        episodio_id=ep.id,
        estado=ep.estado,
        prioridade=triagem.prioridade,
        posicao=lugar.posicao if lugar else None,
        minutos_estimados=lugar.minutos_estimados if lugar else None,
        hora_estimada=lugar.hora_estimada if lugar else None,
        sugestoes=[SugestaoExame(**vars(s)) for s in sugestoes],
    )


@router.post("/episodios/{episodio_id}/iniciar", response_model=RespostaEstado)
def iniciar(
    episodio_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
) -> RespostaEstado:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.iniciar_atendimento(db, ep, medico_id=quem.utilizador_id)
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)


@router.post("/episodios/{episodio_id}/concluir", response_model=RespostaEstado)
def concluir(
    episodio_id: int,
    pedido: PedidoConcluir,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
) -> RespostaEstado:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.concluir(
        db, ep, motivo_confirmado=pedido.motivo_confirmado, medico_id=quem.utilizador_id
    )
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)


@router.post("/episodios/{episodio_id}/desistir", response_model=RespostaEstado)
def desistir(
    episodio_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.balcao, Papel.enfermeiro)),
) -> RespostaEstado:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.desistir(db, ep, utilizador_id=quem.utilizador_id, papel=quem.papel)
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)


@router.get("/episodios/acesso/{codigo_acesso}", response_model=RespostaAcesso)
def acesso(codigo_acesso: str, db: Session = Depends(obter_db)) -> RespostaAcesso:
    ep = db.execute(
        select(models.Episodio).where(
            models.Episodio.codigo_acesso == codigo_acesso.strip().upper()
        )
    ).scalar_one_or_none()
    if ep is None:
        raise NaoEncontrado("codigo desconhecido")
    lugar = episodios.lugar_de(episodios.fila_da_unidade(db, ep.unidade_id), ep.id)
    atendimento = db.execute(
        select(models.Atendimento).where(models.Atendimento.episodio_id == ep.id)
    ).scalar_one_or_none()
    return RespostaAcesso(
        senha=ep.senha,
        estado=ep.estado,
        circuito=ep.circuito,
        posicao=lugar.posicao if lugar else None,
        minutos_estimados=lugar.minutos_estimados if lugar else None,
        hora_estimada=lugar.hora_estimada if lugar else None,
        consultorio=atendimento.consultorio if atendimento else None,
    )
