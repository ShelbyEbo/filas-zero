"""POST /pre-triagem: respostas -> `urgencia` ou `marcar`, mais `nivel_cuidado` (publico).

Anonimo e sem base de dados: nao guarda nada nem audita.
"""

from dataclasses import asdict

from fastapi import APIRouter

from app.schemas import PedidoPreTriagem, RespostaPreTriagem
from app.services import sinais_perigo

router = APIRouter(tags=["pre-triagem"])


@router.post("/pre-triagem", response_model=RespostaPreTriagem)
def pre_triagem(pedido: PedidoPreTriagem) -> RespostaPreTriagem:
    avaliacao = sinais_perigo.avaliar_com_config(
        sinais_perigo=pedido.sinais_perigo, respostas=pedido.respostas
    )
    return RespostaPreTriagem(**asdict(avaliacao))
