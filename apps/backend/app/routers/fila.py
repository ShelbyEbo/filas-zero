"""Fila: ver a fila ordenada (hospital) e chamar o proximo (medico)."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import Papel
from app.erros import PapelProibido
from app.schemas import (
    ItemFilaResposta,
    ItemTriagemResposta,
    PedidoChamar,
    RespostaChamada,
    RespostaFila,
)
from app.services import episodios, tempo_real

router = APIRouter(tags=["fila"])

HOSPITAL = (Papel.balcao, Papel.enfermeiro, Papel.medico, Papel.direccao)


def _item(lugar: episodios.LugarNaFila) -> ItemFilaResposta:
    ep, item = lugar.episodio, lugar.item
    return ItemFilaResposta(
        episodio_id=ep.id,
        senha=ep.senha,
        nome=ep.utente.nome,
        prioridade=ep.triagem.prioridade if ep.triagem else None,
        grupo_prioritario=ep.grupo_prioritario,
        origem=ep.origem,
        excedente=ep.excedente,
        hora_chegada=ep.hora_chegada,
        inicio_espera=item.inicio_espera,
        hora_limite=item.hora_limite if ep.triagem else None,
        posicao=lugar.posicao,
        minutos_estimados=lugar.minutos_estimados,
        hora_estimada=lugar.hora_estimada,
    )


@router.get("/unidades/{unidade_id}/fila", response_model=RespostaFila)
def ver_fila(
    unidade_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(*HOSPITAL)),
) -> RespostaFila:
    if unidade_id != quem.unidade_id:
        raise PapelProibido("so a fila da sua unidade")
    fila = episodios.fila_da_unidade(db, unidade_id)
    return RespostaFila(
        unidade_id=unidade_id,
        normal=[_item(l) for l in fila.normal],
        rapido=[_item(l) for l in fila.rapido],
        triagem=[
            ItemTriagemResposta(
                episodio_id=ep.id,
                senha=ep.senha,
                nome=ep.utente.nome,
                grupo_prioritario=ep.grupo_prioritario,
                hora_chegada=ep.hora_chegada,
            )
            for ep in fila.triagem
        ],
    )


@router.post(
    "/fila/chamar-proximo",
    response_model=RespostaChamada,
    responses={204: {"description": "Fila vazia"}},
)
def chamar_proximo(
    pedido: PedidoChamar,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
):
    ep = episodios.chamar_proximo(
        db,
        unidade_id=quem.unidade_id,
        medico_id=quem.utilizador_id,
        consultorio=pedido.consultorio,
        circuito=pedido.circuito,
    )
    if ep is None:
        return Response(status_code=204)  # fila vazia: nada mudou
    atendimento = episodios.atendimento_de(db, ep)
    db.commit()
    tempo_real.utente_chamado(db, ep)
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return RespostaChamada(
        episodio_id=ep.id,
        senha=ep.senha,
        consultorio=atendimento.consultorio,
        estado=ep.estado,
        hora_chamada=ep.hora_chamada,
    )
