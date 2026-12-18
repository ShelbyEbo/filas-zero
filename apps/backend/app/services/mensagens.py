"""Envio de mensagens: WhatsApp (Cloud API da Meta) e SMS. Simulador ou real.

- CANAL_MODO=simulador: nada sai do servidor. A mensagem so fica registada
  numa caixa de saida em memoria (para os simuladores do frontend e os testes)
  e conta como enviada.
- CANAL_MODO=real:
  - WhatsApp: dentro da janela de 24 h (o utente escreveu ha menos de 24 h)
    pode ir texto livre; fora dela, SO modelos aprovados pela Meta.
  - SMS: ainda sem fornecedor configurado; falha de forma explicita.

Nunca escreve telefones nem textos nos logs (seccao 5.7).
"""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field

import httpx

from app.config import definicoes

log = logging.getLogger(__name__)

API_WHATSAPP = "https://graph.facebook.com/v21.0/{phone_id}/messages"
TIMEOUT_S = 10


@dataclass
class Envio:
    canal: str  # "whatsapp" ou "sms"
    destino: str
    texto: str | None = None
    modelo: str | None = None
    parametros: list[str] = field(default_factory=list)
    interactivo: dict | None = None


# Caixa de saida do modo simulador (memoria, so as ultimas 200).
caixa_saida: deque[Envio] = deque(maxlen=200)


class EnvioFalhou(Exception):
    pass


def em_simulador() -> bool:
    return definicoes.CANAL_MODO != "real"


def enviar_whatsapp(
    destino: str,
    *,
    texto: str | None = None,
    interactivo: dict | None = None,
    modelo: str | None = None,
    parametros: list[str] | None = None,
    janela_aberta: bool,
) -> None:
    """Envia por WhatsApp. Fora da janela de 24 h exige `modelo` aprovado."""
    if not janela_aberta and modelo is None:
        raise EnvioFalhou("fora da janela de 24 h so se enviam modelos aprovados")
    envio = Envio(
        "whatsapp", destino, texto=texto, modelo=modelo,
        parametros=list(parametros or []), interactivo=interactivo,
    )
    if em_simulador():
        caixa_saida.append(envio)
        return

    if modelo is not None and not janela_aberta:
        corpo = {
            "type": "template",
            "template": {
                "name": modelo,
                "language": {"code": "pt_PT"},
                "components": [
                    {"type": "body", "parameters": [{"type": "text", "text": p} for p in envio.parametros]}
                ],
            },
        }
    elif interactivo is not None:
        corpo = {"type": "interactive", "interactive": interactivo}
    else:
        corpo = {"type": "text", "text": {"body": texto or ""}}
    try:
        r = httpx.post(
            API_WHATSAPP.format(phone_id=definicoes.WHATSAPP_PHONE_ID),
            headers={"Authorization": f"Bearer {definicoes.WHATSAPP_TOKEN}"},
            json={"messaging_product": "whatsapp", "to": destino, **corpo},
            timeout=TIMEOUT_S,
        )
        r.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("envio WhatsApp falhou (%s)", type(exc).__name__)
        raise EnvioFalhou("envio WhatsApp falhou") from exc


def enviar_sms(destino: str, texto: str) -> None:
    if em_simulador():
        caixa_saida.append(Envio("sms", destino, texto=texto))
        return
    raise EnvioFalhou("sem fornecedor de SMS configurado")
