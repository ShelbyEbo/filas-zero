"""Adaptador WhatsApp (Cloud API da Meta) <-> conversa.py.

- GET de verificacao: hub.mode=subscribe e hub.verify_token certo -> devolve hub.challenge.
- POST: assinatura `X-Hub-Signature-256: sha256=<hmac>` do corpo cru com
  WHATSAPP_APP_SECRET; sem segredo configurado, rejeita sempre.
- Idempotencia pelos ultimos 20 ids de mensagem (conversa.ja_processada).
- As opcoes da conversa vao como botoes (ate 3) ou lista (ate 10); o id de
  cada botao e a tecla, para a conversa receber o mesmo que no USSD.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from app.config import definicoes
from app.services.conversa import Ecra

MAX_BOTOES = 3
MAX_LINHAS_LISTA = 10


@dataclass(frozen=True)
class MensagemRecebida:
    id: str
    de: str  # numero do remetente (wa_id)
    texto: str


def verificar_subscricao(modo: str | None, token: str | None, desafio: str | None) -> str | None:
    esperado = definicoes.WHATSAPP_VERIFY_TOKEN
    if modo == "subscribe" and esperado and token and hmac.compare_digest(token, esperado):
        return desafio
    return None


def assinatura_valida(corpo: bytes, cabecalho: str | None) -> bool:
    segredo = definicoes.WHATSAPP_APP_SECRET
    if not segredo or not cabecalho or not cabecalho.startswith("sha256="):
        return False
    esperado = hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(cabecalho.removeprefix("sha256="), esperado)


def assinar(corpo: bytes, segredo: str) -> str:
    """O cabecalho que a Meta enviaria (para testes e simuladores)."""
    return "sha256=" + hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()


def extrair_mensagens(payload: dict) -> list[MensagemRecebida]:
    """Mensagens de texto e respostas a botoes/listas. Ignora estados e o resto."""
    recebidas = []
    for entrada in payload.get("entry", []) or []:
        for mudanca in entrada.get("changes", []) or []:
            for m in (mudanca.get("value") or {}).get("messages", []) or []:
                tipo = m.get("type")
                if tipo == "text":
                    texto = (m.get("text") or {}).get("body", "")
                elif tipo == "interactive":
                    i = m.get("interactive") or {}
                    texto = (i.get("button_reply") or i.get("list_reply") or {}).get("id", "")
                elif tipo == "button":
                    texto = (m.get("button") or {}).get("payload", "")
                else:
                    continue
                if m.get("id") and m.get("from"):
                    recebidas.append(MensagemRecebida(m["id"], m["from"], texto))
    return recebidas


def interactivo(ecra: Ecra) -> dict | None:
    """Botoes ou lista para as opcoes; None se o ecra for so texto."""
    if not ecra.opcoes:
        return None
    if len(ecra.opcoes) <= MAX_BOTOES:
        return {
            "type": "button",
            "body": {"text": ecra.texto},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": tecla, "title": rotulo[:20]}}
                    for tecla, rotulo in ecra.opcoes
                ]
            },
        }
    return {
        "type": "list",
        "body": {"text": ecra.texto},
        "action": {
            "button": "Escolher",
            "sections": [
                {
                    "title": "Opcoes",
                    "rows": [
                        {"id": tecla, "title": rotulo[:24]}
                        for tecla, rotulo in ecra.opcoes[:MAX_LINHAS_LISTA]
                    ],
                }
            ],
        },
    }
