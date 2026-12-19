"""Previsao da procura (fase 13): chegadas por hora, pela media historica.

Para um dia, olha para o mesmo dia da semana nas ultimas N semanas
(config/perfis_unidade.yaml, `previsao.semanas`) e faz a media por hora.
So conta semanas desde a primeira chegada da unidade: uma unidade nova nao
fica com uma media puxada para baixo por semanas em que nao existia.
Ninguem e identificado: so contagens por hora.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.services import episodios, perfis, relogio

SEMANAS_PADRAO = 8
DIAS_SEMANA = ("segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo")


def _semanas() -> int:
    return int((perfis.config().get("previsao") or {}).get("semanas", SEMANAS_PADRAO))


def procura(db: Session, unidade_id: int, dia: date | None = None) -> dict:
    dia = dia or episodios.dia_luanda(relogio.agora())
    semanas = _semanas()
    anteriores = [dia - timedelta(weeks=k) for k in range(1, semanas + 1)]

    primeira = db.execute(
        select(func.min(models.Episodio.hora_chegada)).where(
            models.Episodio.unidade_id == unidade_id, models.Episodio.hora_chegada.is_not(None)
        )
    ).scalar_one()
    if primeira is None:
        anteriores = []  # unidade sem nenhuma chegada: nada a prever
    else:
        desde = episodios.dia_luanda(primeira)
        anteriores = [d for d in anteriores if d >= desde]

    por_hora: Counter[int] = Counter()
    if anteriores:
        inicio, _ = episodios.limites_dia_luanda(min(anteriores))
        _, fim = episodios.limites_dia_luanda(max(anteriores))
        chegadas = db.execute(
            select(models.Episodio.hora_chegada).where(
                models.Episodio.unidade_id == unidade_id,
                models.Episodio.hora_chegada >= inicio,
                models.Episodio.hora_chegada < fim,
            )
        ).scalars()
        dias = set(anteriores)
        for h in chegadas:
            local = h.astimezone(episodios.FUSO_LUANDA)
            if local.date() in dias:
                por_hora[local.hour] += 1

    n = len(anteriores)
    media = {f"{h:02d}": round(c / n, 1) for h, c in sorted(por_hora.items())} if n else {}
    return {
        "unidade_id": unidade_id,
        "dia": dia.isoformat(),
        "dia_semana": DIAS_SEMANA[dia.weekday()],
        "semanas_usadas": n,
        "chegadas_por_hora": media,
        "hora_pico": max(media, key=lambda h: (media[h], h)) if media else None,
        "total_previsto": round(sum(media.values()), 1) if media else 0,
    }
