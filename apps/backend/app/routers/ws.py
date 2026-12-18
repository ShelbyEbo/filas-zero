"""WebSocket: /ws/fila (hospital, JWT), /ws/sala (aberto) e /ws/utente (codigo).

Ligacoes recusadas fecham com o codigo 1008 (violacao de politica) antes de
aceitar. Os clientes so recebem: o que mandarem e ignorado.
"""

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select

from app import models
from app.auth import ler_token
from app.deps import sessao_fora_do_pedido
from app.enums import CanalWS, Papel
from app.erros import NaoAutorizado
from app.services.tempo_real import Ligacao, gestor

router = APIRouter(tags=["tempo-real"])

HOSPITAL = frozenset({Papel.balcao, Papel.enfermeiro, Papel.medico, Papel.direccao})
RECUSADA = status.WS_1008_POLICY_VIOLATION


async def _servir(websocket: WebSocket, canal: CanalWS, unidade_id: int, episodio_id=None) -> None:
    await websocket.accept()
    ligacao = Ligacao(
        ws=websocket,
        loop=asyncio.get_running_loop(),
        canal=canal,
        unidade_id=unidade_id,
        episodio_id=episodio_id,
    )
    gestor.registar(ligacao)
    try:
        while True:
            await websocket.receive_text()  # mantem a ligacao; o conteudo ignora-se
    except WebSocketDisconnect:
        pass
    finally:
        gestor.remover(ligacao)


@router.websocket("/ws/fila/{unidade_id}")
async def ws_fila(websocket: WebSocket, unidade_id: int, token: str | None = None) -> None:
    """Canal hospital: JWT validado na ligacao, papel do hospital e da mesma unidade."""
    try:
        sessao = ler_token(token or "")
    except NaoAutorizado:
        await websocket.close(code=RECUSADA)
        return
    if sessao.papel not in HOSPITAL or sessao.unidade_id != unidade_id:
        await websocket.close(code=RECUSADA)
        return
    await _servir(websocket, CanalWS.hospital, unidade_id)


@router.websocket("/ws/sala/{unidade_id}")
async def ws_sala(websocket: WebSocket, unidade_id: int) -> None:
    """Ecra da sala: sem autenticacao, so recebe senha, consultorio e estado."""
    await _servir(websocket, CanalWS.sala, unidade_id)


def _procurar_episodio(websocket: WebSocket, codigo_acesso: str):
    """Sessao so para esta pesquisa: com Depends(obter_db) ficaria presa
    enquanto a ligacao durasse, e muitos utentes esgotariam o pool."""
    with sessao_fora_do_pedido(websocket.app) as db:
        return db.execute(
            select(models.Episodio.id, models.Episodio.unidade_id).where(
                models.Episodio.codigo_acesso == codigo_acesso.strip().upper()
            )
        ).first()


@router.websocket("/ws/utente/{codigo_acesso}")
async def ws_utente(websocket: WebSocket, codigo_acesso: str) -> None:
    """O proprio codigo autentica: so recebe o estado do seu episodio."""
    encontrado = await run_in_threadpool(_procurar_episodio, websocket, codigo_acesso)
    if encontrado is None:
        await websocket.close(code=RECUSADA)
        return
    episodio_id, unidade_id = encontrado
    await _servir(websocket, CanalWS.utente, unidade_id, episodio_id=episodio_id)
