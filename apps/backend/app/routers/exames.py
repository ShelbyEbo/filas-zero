"""Exames: o enfermeiro pede, o medico autoriza ou recusa, o enfermeiro regista
o resultado.

Quem pede e sempre o enfermeiro; `sugerido_pelo_sistema` regista se o pedido
veio de uma sugestao do «Da Tempo». Tudo fica na auditoria.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import Papel
from app.schemas import PedidoDecisaoExame, PedidoExame, PedidoResultado, RespostaExame
from app.services import episodios, tempo_real

router = APIRouter(tags=["exames"])


def _resposta(exame: models.Exame) -> RespostaExame:
    return RespostaExame(
        id=exame.id,
        episodio_id=exame.episodio_id,
        tipo=exame.tipo,
        estado=exame.estado,
        sugerido_pelo_sistema=exame.sugerido_pelo_sistema,
        pedido_em=exame.pedido_em,
        decidido_em=exame.decidido_em,
        resultado=exame.resultado,
        resultado_em=exame.resultado_em,
    )


@router.post("/exames", response_model=RespostaExame, status_code=201)
def pedir(
    pedido: PedidoExame,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.enfermeiro)),
) -> RespostaExame:
    ep = episodios.obter_da_unidade(db, pedido.episodio_id, quem.unidade_id)
    exame = episodios.pedir_exame(
        db,
        ep,
        tipo=pedido.tipo,
        sugerido_pelo_sistema=pedido.sugerido_pelo_sistema,
        enfermeiro_id=quem.utilizador_id,
    )
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _resposta(exame)


@router.post("/exames/{exame_id}/decisao", response_model=RespostaExame)
def decidir(
    exame_id: int,
    pedido: PedidoDecisaoExame,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
) -> RespostaExame:
    exame = episodios.obter_exame_da_unidade(db, exame_id, quem.unidade_id)
    episodios.decidir_exame(db, exame, autorizar=pedido.autorizar, medico_id=quem.utilizador_id)
    db.commit()
    tempo_real.fila_actualizada(db, quem.unidade_id)
    return _resposta(exame)


@router.post("/exames/{exame_id}/resultado", response_model=RespostaExame)
def resultado(
    exame_id: int,
    pedido: PedidoResultado,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.enfermeiro)),
) -> RespostaExame:
    exame = episodios.obter_exame_da_unidade(db, exame_id, quem.unidade_id)
    episodios.registar_resultado(
        db, exame, resultado=pedido.resultado, enfermeiro_id=quem.utilizador_id
    )
    db.commit()
    tempo_real.resultado_pronto(db, exame)
    return _resposta(exame)
