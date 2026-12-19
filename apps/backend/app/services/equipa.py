"""Equipa da unidade (direccao): cadastrar medicos e pô-los activos ou nao.

Quem esta activo conta para a previsao da fila e pode entrar; quem nao esta, nao.
"""

from __future__ import annotations

import re
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import auth, models
from app.enums import Papel
from app.erros import NaoEncontrado
from app.services.auditoria import auditar

# Sem 0/O e 1/I/l, para ditar sem enganos.
_ALFABETO = "abcdefghjkmnpqrstuvwxyz23456789"
TAMANHO_PALAVRA_PASSE = 10


def _proximo_utilizador(db: Session, papel: Papel) -> str:
    """medico7, se ja houver medico1..medico6 (o nome de utilizador e unico)."""
    existentes = db.execute(
        select(models.Profissional.utilizador).where(
            models.Profissional.utilizador.like(f"{papel.value}%")
        )
    ).scalars()
    numeros = [
        int(m.group(1)) for u in existentes if (m := re.fullmatch(rf"{papel.value}(\d+)", u))
    ]
    return f"{papel.value}{max(numeros, default=0) + 1}"


def criar_medico(
    db: Session,
    *,
    unidade_id: int,
    nome: str,
    especialidade: str,
    consultorio: str,
    director_id: int,
) -> tuple[models.Profissional, str]:
    """Cria o medico, activo. Devolve-o com a palavra-passe temporaria (so desta vez)."""
    palavra_passe = "".join(secrets.choice(_ALFABETO) for _ in range(TAMANHO_PALAVRA_PASSE))
    prof = models.Profissional(
        unidade_id=unidade_id,
        nome=nome.strip(),
        utilizador=_proximo_utilizador(db, Papel.medico),
        palavra_passe_hash=auth.hash_palavra_passe(palavra_passe),
        papel=Papel.medico.value,
        especialidade=especialidade.strip(),
        consultorio=consultorio.strip(),
        activo=True,
    )
    db.add(prof)
    db.flush()
    auditar(
        db,
        accao="criar_profissional",
        entidade="profissional",
        entidade_id=prof.id,
        utilizador_id=director_id,
        papel=Papel.direccao,
    )
    return prof, palavra_passe


def mudar_activo(
    db: Session, *, profissional_id: int, activo: bool, unidade_id: int, director_id: int
) -> models.Profissional:
    prof = db.get(models.Profissional, profissional_id)
    if prof is None or prof.unidade_id != unidade_id:
        raise NaoEncontrado("profissional nao encontrado", {"profissional_id": profissional_id})
    prof.activo = activo
    auditar(
        db,
        accao="activar_profissional" if activo else "desactivar_profissional",
        entidade="profissional",
        entidade_id=prof.id,
        utilizador_id=director_id,
        papel=Papel.direccao,
    )
    db.flush()
    return prof
