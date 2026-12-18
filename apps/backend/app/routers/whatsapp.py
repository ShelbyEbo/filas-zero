"""Webhook da Meta: GET de verificacao e POST de mensagens.

O POST confere a assinatura X-Hub-Signature-256, responde 200 logo e processa
em segundo plano (a Meta repete o envio se demorarmos). A idempotencia pelos
ultimos 20 ids garante que uma repeticao nao avanca a conversa duas vezes.
"""

import json
import logging

from fastapi import APIRouter, BackgroundTasks, Query, Request
from fastapi.responses import PlainTextResponse

from app import crypto
from app.deps import sessao_fora_do_pedido
from app.enums import Canal
from app.services import conversa, mensagens, notificacoes
from app.services.canais import whatsapp

log = logging.getLogger(__name__)
router = APIRouter(tags=["whatsapp"])


@router.get("/webhooks/whatsapp", response_class=PlainTextResponse)
def verificar(
    modo: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    desafio: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    resposta = whatsapp.verificar_subscricao(modo, token, desafio)
    if resposta is None:
        return PlainTextResponse("recusado", status_code=403)
    return PlainTextResponse(resposta)


def processar_mensagens(app, recebidas: list[whatsapp.MensagemRecebida]) -> None:
    """Uma a uma: conversa, resposta e notificacoes. Um erro nao trava as outras."""
    for m in recebidas:
        try:
            with sessao_fora_do_pedido(app) as db:
                sessao = conversa.obter_sessao(db, Canal.whatsapp.value, crypto.hash_pesquisa(m.de))
                if conversa.ja_processada(sessao, m.id):
                    db.commit()
                    continue
                conversa.registar_entrada(sessao)
                ecra = conversa.processar(
                    db, canal=Canal.whatsapp, sessao=sessao, entrada=m.texto, telefone=m.de
                )
                db.commit()
                mensagens.enviar_whatsapp(
                    m.de,
                    texto=ecra.desenhar(),
                    interactivo=whatsapp.interactivo(ecra),
                    janela_aberta=True,  # o utente acabou de escrever
                )
                if ecra.episodio_id is not None:
                    notificacoes.enviar_pendentes(db, ecra.episodio_id)
                    db.commit()
        except Exception:  # noqa: BLE001
            log.exception("erro a processar mensagem WhatsApp")


@router.post("/webhooks/whatsapp")
async def receber(request: Request, tarefas: BackgroundTasks) -> dict:
    corpo = await request.body()
    if not whatsapp.assinatura_valida(corpo, request.headers.get("x-hub-signature-256")):
        return PlainTextResponse("assinatura invalida", status_code=403)
    try:
        payload = json.loads(corpo or b"{}")
    except ValueError:
        return PlainTextResponse("corpo invalido", status_code=400)
    recebidas = whatsapp.extrair_mensagens(payload)
    if recebidas:
        tarefas.add_task(processar_mensagens, request.app, recebidas)
    return {"recebidas": len(recebidas)}
