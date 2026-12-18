"""POST /avaliacoes (publico): avaliacao anonima (seccao 5.7).

Nao audita e nao devolve o id da avaliacao: nada liga a nota ao episodio.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import obter_db
from app.schemas import PedidoAvaliacao, RespostaAvaliacao
from app.services import episodios

router = APIRouter(tags=["avaliacoes"])


@router.post("/avaliacoes", response_model=RespostaAvaliacao, status_code=201)
def avaliar(pedido: PedidoAvaliacao, db: Session = Depends(obter_db)) -> RespostaAvaliacao:
    semana = episodios.avaliar(
        db, codigo_acesso=pedido.codigo_acesso, nota=pedido.nota, comentario=pedido.comentario
    )
    db.commit()
    return RespostaAvaliacao(semana=semana)
