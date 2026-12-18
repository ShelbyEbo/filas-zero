"""Auditoria: quem fez o que, a que entidade, sem dados pessoais (seccao 5.7).

`auditar(...)` recebe so identificadores. O `detalhe` aceita valores simples
(ex.: prioridade anterior e nova) mas recusa qualquer chave que cheire a
dado pessoal: nome, telefone, documento, data de nascimento, palavra-passe.
Isso e um erro de programacao, por isso levanta ValueError (500), nunca
grava em silencio.

Nao faz commit (regra de ouro 5): fica na transaccao de quem chama.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app import models
from app.enums import Papel

# Fragmentos de chave proibidos no detalhe (comparacao em minusculas).
_CHAVES_PESSOAIS = (
    "nome",
    "telefone",
    "documento",
    "nascimento",
    "palavra_passe",
    "codigo_acesso",  # segredo do utente: nunca em logs nem auditoria
    "morada",
    "email",
)

_TIPOS_SIMPLES = (str, int, float, bool, type(None))


class DadoPessoalNaAuditoria(ValueError):
    """Tentativa de gravar um dado pessoal na auditoria."""


def _validar(valor, caminho: str = "detalhe") -> None:
    if isinstance(valor, dict):
        for chave, sub in valor.items():
            chave_min = str(chave).lower()
            if any(p in chave_min for p in _CHAVES_PESSOAIS):
                raise DadoPessoalNaAuditoria(f"{caminho}.{chave} parece um dado pessoal")
            _validar(sub, f"{caminho}.{chave}")
    elif isinstance(valor, (list, tuple)):
        for i, sub in enumerate(valor):
            _validar(sub, f"{caminho}[{i}]")
    elif not isinstance(valor, _TIPOS_SIMPLES):
        raise DadoPessoalNaAuditoria(
            f"{caminho}: so valores simples (recebido {type(valor).__name__})"
        )


def auditar(
    db: Session,
    *,
    accao: str,
    entidade: str,
    entidade_id: int | None = None,
    utilizador_id: int | None = None,
    papel: Papel | str | None = None,
    detalhe: dict | None = None,
) -> models.Auditoria:
    """Acrescenta uma linha de auditoria a transaccao actual."""
    if detalhe is not None:
        _validar(detalhe)
    linha = models.Auditoria(
        utilizador_id=utilizador_id,
        papel=Papel(papel).value if papel is not None else None,
        accao=accao,
        entidade=entidade,
        entidade_id=entidade_id,
        detalhe=detalhe or None,
    )
    db.add(linha)
    db.flush()
    return linha
