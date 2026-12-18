"""POST /simulador/mensagem: os simuladores do frontend falam com conversa.py.

So com CANAL_MODO=simulador (senao 404). As sessoes do simulador ficam num
canal proprio ("sim_whatsapp", "sim_ussd"), separadas das reais.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crypto
from app.config import definicoes
from app.deps import obter_db
from app.erros import NaoEncontrado
from app.schemas import OpcaoEcra, PedidoSimulador, RespostaSimulador
from app.services import conversa, notificacoes
from app.services.canais import ussd, whatsapp


def _so_em_simulador() -> None:
    if definicoes.CANAL_MODO == "real":
        raise NaoEncontrado("nao encontrado")


router = APIRouter(tags=["simulador"], dependencies=[Depends(_so_em_simulador)])


@router.post("/simulador/mensagem", response_model=RespostaSimulador)
def mensagem(pedido: PedidoSimulador, db: Session = Depends(obter_db)) -> RespostaSimulador:
    sessao = conversa.obter_sessao(
        db, f"sim_{pedido.canal}", crypto.hash_pesquisa(pedido.identificador)
    )
    conversa.registar_entrada(sessao)
    ecra = conversa.processar(
        db, canal=pedido.canal, sessao=sessao, entrada=pedido.texto, telefone=pedido.identificador
    )
    db.commit()
    if ecra.episodio_id is not None:
        notificacoes.enviar_pendentes(db, ecra.episodio_id)
        db.commit()
    return RespostaSimulador(
        texto=ecra.texto,
        opcoes=[OpcaoEcra(tecla=t, rotulo=r) for t, r in ecra.opcoes],
        fim=ecra.fim,
        texto_livre=ecra.texto_livre,
        ussd=ussd.desenhar(ecra),
        whatsapp=whatsapp.interactivo(ecra),
        episodio_id=ecra.episodio_id,
    )
