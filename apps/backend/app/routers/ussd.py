"""POST /ussd: callback da operadora. Responde em texto "CON ..." ou "END ...".

Aceita o corpo em formulario (application/x-www-form-urlencoded, o mais
comum) ou JSON, com `sessionId`, `phoneNumber` e `text`. O formato exacto
confirma-se com cada operadora (ponto em aberto do guia). Se
USSD_SHARED_SECRET estiver definido, exige-o no cabecalho X-USSD-Secret.
Qualquer erro devolve um END educado: a operadora espera sempre texto.
"""

import json
import logging
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.deps import obter_db
from app.enums import Canal
from app.services import conversa, notificacoes
from app.services.canais import ussd

log = logging.getLogger(__name__)
router = APIRouter(tags=["ussd"])

INDISPONIVEL = "END Servico indisponivel. Tente mais tarde."


async def _campos(request: Request) -> dict:
    corpo = await request.body()
    if "json" in request.headers.get("content-type", ""):
        dados = json.loads(corpo or b"{}")
        return {k: str(v) for k, v in dados.items() if v is not None}
    return {k: v[0] for k, v in parse_qs(corpo.decode(), keep_blank_values=True).items()}


@router.post("/ussd", response_class=PlainTextResponse)
async def callback(request: Request, db: Session = Depends(obter_db)) -> PlainTextResponse:
    if not ussd.segredo_valido(request.headers.get("x-ussd-secret")):
        return PlainTextResponse("END Pedido recusado.", status_code=403)
    try:
        campos = await _campos(request)
    except (ValueError, UnicodeDecodeError):
        return PlainTextResponse(INDISPONIVEL, status_code=400)
    session_id = (campos.get("sessionId") or "")[:80]
    if not session_id:
        return PlainTextResponse(INDISPONIVEL, status_code=400)

    def _atender() -> str:
        sessao = conversa.obter_sessao(db, Canal.ussd.value, session_id)
        ecra = conversa.processar(
            db,
            canal=Canal.ussd,
            sessao=sessao,
            entrada=ussd.entrada_actual(campos.get("text")),
            telefone=campos.get("phoneNumber"),
        )
        db.commit()
        if ecra.episodio_id is not None:
            notificacoes.enviar_pendentes(db, ecra.episodio_id)  # SMS de confirmacao
            db.commit()
        return ussd.desenhar(ecra)

    try:
        return PlainTextResponse(await run_in_threadpool(_atender))
    except Exception:  # noqa: BLE001 - a operadora precisa sempre de uma resposta
        log.exception("erro no callback USSD")
        db.rollback()
        return PlainTextResponse(INDISPONIVEL)
