"""Tarefas em segundo plano (fase 9): um ciclo asyncio de 30 segundos.

Cada passo e uma funcao normal que os testes chamam directamente, com o
relogio fixo:

- marcar_faltas: um episodio `marcado` cuja hora marcada passou ha mais do que
  a tolerancia da unidade (`unidades.tolerancia_falta_min`, 15) passa a
  `faltou` e a vaga fica `libertada`, utilizavel por qualquer tipo.
- limpar_sessoes_canal: apaga as conversas (USSD/WhatsApp) paradas ha mais de
  24 horas.

O ciclo arranca no arranque da app sem o bloquear (asyncio.create_task) e
corre os passos numa thread, para nunca prender o event loop. Um erro num
passo fica no log e o ciclo continua.

Os passos nao fazem commit; executar_ciclo faz um commit no fim.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models
from app.enums import EstadoEpisodio
from app.services import episodios, relogio, vagas

log = logging.getLogger(__name__)

INTERVALO_S = 30
IDADE_MAX_SESSAO = timedelta(hours=24)


def marcar_faltas(db: Session, agora: datetime | None = None) -> list[int]:
    """marcado -> faltou depois da tolerancia; liberta a vaga. Devolve os ids."""
    agora = agora or relogio.agora()
    candidatos = db.execute(
        select(models.Episodio.id, models.Episodio.hora_marcada, models.Unidade.tolerancia_falta_min)
        .join(models.Unidade, models.Unidade.id == models.Episodio.unidade_id)
        .where(
            models.Episodio.estado == EstadoEpisodio.marcado.value,
            models.Episodio.hora_marcada.is_not(None),
            models.Episodio.hora_marcada < agora,
        )
    ).all()

    faltaram: list[int] = []
    for episodio_id, hora_marcada, tolerancia in candidatos:
        if agora <= hora_marcada + timedelta(minutes=tolerancia):
            continue
        # SKIP LOCKED: se o balcao estiver a confirmar a chegada agora, nao se mexe.
        ep = db.execute(
            select(models.Episodio)
            .where(
                models.Episodio.id == episodio_id,
                models.Episodio.estado == EstadoEpisodio.marcado.value,
            )
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if ep is None:
            continue
        episodios.transitar(db, ep, EstadoEpisodio.faltou)  # auditado, sem utilizador
        if ep.vaga_id is not None:
            vagas.libertar(db, ep.vaga_id)
        faltaram.append(ep.id)
    return faltaram


def limpar_sessoes_canal(
    db: Session, agora: datetime | None = None, idade_max: timedelta = IDADE_MAX_SESSAO
) -> int:
    """Apaga as sessoes de canal paradas ha mais de `idade_max`. Devolve quantas."""
    limite = (agora or relogio.agora()) - idade_max
    resultado = db.execute(
        delete(models.SessaoCanal).where(models.SessaoCanal.actualizada_em < limite)
    )
    return resultado.rowcount or 0


PASSOS: tuple[Callable[[Session], object], ...] = (marcar_faltas, limpar_sessoes_canal)


def executar_ciclo(db: Session | None = None) -> None:
    """Corre todos os passos numa sessao e faz commit. Cada passo isolado."""
    from app.database import sessao  # tardio: importar este modulo nao liga a base

    gerador = None
    if db is None:
        gerador = sessao()
        db = next(gerador)
    try:
        for passo in PASSOS:
            try:
                with db.begin_nested():
                    passo(db)
            except Exception:  # noqa: BLE001
                log.exception("tarefa %s falhou", passo.__name__)
        db.commit()
    finally:
        if gerador is not None:
            gerador.close()


async def ciclo(intervalo: float = INTERVALO_S, passo: Callable[[], None] | None = None) -> None:
    """Repete `passo` a cada `intervalo` segundos, numa thread, ate ser cancelado."""
    passo = passo or executar_ciclo
    while True:
        try:
            await asyncio.to_thread(passo)
        except Exception:  # noqa: BLE001
            log.exception("ciclo de tarefas falhou")
        await asyncio.sleep(intervalo)


def iniciar(intervalo: float = INTERVALO_S, passo: Callable[[], None] | None = None) -> asyncio.Task:
    """Arranca o ciclo sem bloquear quem chama (o arranque da app)."""
    return asyncio.create_task(ciclo(intervalo, passo or executar_ciclo), name="tarefas-fila-zero")


async def parar(tarefa: asyncio.Task) -> None:
    tarefa.cancel()
    try:
        await tarefa
    except asyncio.CancelledError:
        pass
