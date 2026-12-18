"""Adaptador USSD: callback da operadora <-> conversa.py.

Corpo padrao (a confirmar com cada operadora): `sessionId`, `phoneNumber`,
`text`. O `text` e cumulativo ("1*2*Joao"): a entrada nova e o ultimo
segmento. Resposta em texto: "CON ..." (continua) ou "END ..." (termina),
com no maximo 160 caracteres por ecra.
"""

from __future__ import annotations

import hmac

from app.config import definicoes
from app.services.conversa import Ecra

LIMITE = 160


def entrada_actual(text: str | None) -> str | None:
    """'' -> None (inicio da sessao); '1*2*Joao' -> 'Joao'."""
    if not text:
        return None
    return text.split("*")[-1]


def desenhar(ecra: Ecra) -> str:
    texto = ("END " if ecra.fim else "CON ") + ecra.desenhar()
    # A conversa ja pagina para caber; isto e so uma rede de seguranca.
    return texto[:LIMITE]


def segredo_valido(fornecido: str | None) -> bool:
    """Se USSD_SHARED_SECRET estiver definido, o pedido tem de o trazer."""
    esperado = definicoes.USSD_SHARED_SECRET
    if not esperado:
        return True
    return hmac.compare_digest((fornecido or "").encode(), esperado.encode())
