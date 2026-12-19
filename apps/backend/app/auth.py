"""JWT e palavras-passe (seccao 2: JWT de 8 h para os papeis do hospital).

- Palavras-passe com bcrypt.
- O token leva so identificadores: id do profissional, papel e unidade.
  Nunca nome, telefone ou documento.
- A expiracao verifica-se contra services/relogio.agora() (regra de ouro 6),
  nao contra a hora real, para que os testes e a demonstracao possam fixar
  e avancar o relogio.
- Sala e utente nao tem conta: nao passam por aqui.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.config import definicoes
from app.enums import Papel
from app.erros import NaoAutorizado
from app.services import relogio

ALGORITMO = "HS256"

# Hash de referencia para gastar o mesmo tempo quando o utilizador nao existe
# (nao revela, pelo tempo de resposta, que utilizadores existem).
_HASH_FICTICIO = bcrypt.hashpw(b"nao-existe", bcrypt.gensalt()).decode()


@dataclass(frozen=True)
class Sessao:
    """O que se sabe de quem fez o pedido, tirado do token."""

    utilizador_id: int
    papel: Papel
    unidade_id: int
    expira_em: datetime


# --- Palavras-passe -------------------------------------------------------


def hash_palavra_passe(palavra_passe: str) -> str:
    return bcrypt.hashpw(palavra_passe.encode(), bcrypt.gensalt()).decode()


def verificar_palavra_passe(palavra_passe: str, palavra_passe_hash: str) -> bool:
    try:
        return bcrypt.checkpw(palavra_passe.encode(), palavra_passe_hash.encode())
    except ValueError:
        return False


def autenticar(db: Session, utilizador: str, palavra_passe: str) -> models.Profissional:
    """Devolve o profissional activo com estas credenciais, ou NaoAutorizado (401)."""
    prof = db.execute(
        select(models.Profissional).where(models.Profissional.utilizador == utilizador)
    ).scalar_one_or_none()
    hash_guardado = prof.palavra_passe_hash if prof else _HASH_FICTICIO
    valida = verificar_palavra_passe(palavra_passe, hash_guardado)
    if prof is None or not valida or not prof.activo:
        raise NaoAutorizado("credenciais invalidas")
    return prof


# --- JWT ------------------------------------------------------------------


def criar_token(prof: models.Profissional) -> tuple[str, datetime]:
    """JWT com validade de JWT_EXPIRA_HORAS (8 h). Devolve (token, expira_em)."""
    emitido = relogio.agora()
    expira = emitido + timedelta(hours=definicoes.JWT_EXPIRA_HORAS)
    carga = {
        "sub": str(prof.id),
        "papel": Papel(prof.papel).value,
        "unidade_id": prof.unidade_id,
        "iat": int(emitido.timestamp()),
        "exp": int(expira.timestamp()),
    }
    return jwt.encode(carga, definicoes.JWT_SECRET, algorithm=ALGORITMO), expira


def ler_token(token: str) -> Sessao:
    """Valida assinatura e expiracao. Qualquer falha devolve NaoAutorizado (401)."""
    try:
        carga = jwt.decode(
            token,
            definicoes.JWT_SECRET,
            algorithms=[ALGORITMO],
            # A expiracao confere-se abaixo, com o relogio do sistema. O iat tambem
            # nao se confere com a hora real: com o relogio da demonstracao a frente
            # (ex. 09:00 fixas ainda de madrugada) todos os tokens pareciam do futuro.
            options={
                "verify_exp": False,
                "verify_iat": False,
                "require": ["sub", "papel", "unidade_id", "exp"],
            },
        )
        expira = datetime.fromtimestamp(int(carga["exp"]), tz=timezone.utc)
        sessao = Sessao(
            utilizador_id=int(carga["sub"]),
            papel=Papel(carga["papel"]),
            unidade_id=int(carga["unidade_id"]),
            expira_em=expira,
        )
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise NaoAutorizado("token invalido") from exc
    if relogio.agora() >= expira:
        raise NaoAutorizado("token expirado")
    return sessao
