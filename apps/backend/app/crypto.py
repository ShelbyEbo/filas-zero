"""Cifra (Fernet) e hash de pesquisa (HMAC-SHA256).

Duas chaves distintas: ENCRYPTION_KEY cifra; HASH_KEY so para pesquisa.
Guardamos documento e telefone cifrados e um hash para procurar sem decifrar
(regra de ouro 9 e seccao 5.7).
"""

import hashlib
import hmac

from cryptography.fernet import Fernet

from app.config import definicoes

_fernet = Fernet(definicoes.ENCRYPTION_KEY.encode())


def cifrar(texto: str) -> str:
    """Cifra uma string e devolve o token Fernet (str)."""
    return _fernet.encrypt(texto.encode()).decode()


def decifrar(token: str) -> str:
    """Decifra um token Fernet e devolve o texto original."""
    return _fernet.decrypt(token.encode()).decode()


def hash_pesquisa(texto: str) -> str:
    """HMAC-SHA256 deterministico (hex) para indexar e procurar.

    Normaliza removendo espacos nas pontas para que a mesma entrada
    produza sempre o mesmo hash.
    """
    chave = definicoes.HASH_KEY.encode()
    return hmac.new(chave, texto.strip().encode(), hashlib.sha256).hexdigest()
