"""Tempo real: gestor de ligacoes WebSocket e os quatro eventos (seccao 6).

Tres canais, com payloads separados:
- hospital (/ws/fila/{unidade_id}, JWT): todos os eventos da unidade, sem nomes.
- sala     (/ws/sala/{unidade_id}, aberto): so `senha`, `consultorio` e `estado`.
- utente   (/ws/utente/{codigo_acesso}): so o seu estado, posicao e hora estimada.

Envelope: {"evento": "FilaActualizada", "dados": {...}, "em": "2026-12-18T09:00:00Z"}.
AlertaUrgente e ResultadoPronto vao so para o canal hospital.

Os routers publicam so DEPOIS do commit (regra de ouro 5). Publicar nunca
faz falhar o pedido HTTP: um erro aqui so fica no log.

Gestor em memoria (um so processo uvicorn, 1 worker). Cada ligacao guarda o
seu event loop: os routers sincronos correm em threads e enviam para o loop
da ligacao com run_coroutine_threadsafe.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.enums import PRIORIDADES_URGENTES, CanalWS, EstadoEpisodio, EventoTempoReal, Prioridade
from app.services import episodios, relogio

log = logging.getLogger(__name__)

TIMEOUT_ENVIO_S = 5


@dataclass(eq=False)
class Ligacao:
    ws: WebSocket
    loop: asyncio.AbstractEventLoop
    canal: CanalWS
    unidade_id: int
    episodio_id: int | None = None  # so no canal utente


class Gestor:
    """Registo das ligacoes abertas, por unidade e por canal."""

    def __init__(self) -> None:
        self._trinco = threading.Lock()
        self._ligacoes: list[Ligacao] = []

    def registar(self, ligacao: Ligacao) -> None:
        with self._trinco:
            self._ligacoes.append(ligacao)

    def remover(self, ligacao: Ligacao) -> None:
        with self._trinco:
            if ligacao in self._ligacoes:
                self._ligacoes.remove(ligacao)

    def ligacoes(self, unidade_id: int, canal: CanalWS | None = None) -> list[Ligacao]:
        with self._trinco:
            return [
                l
                for l in self._ligacoes
                if l.unidade_id == unidade_id and (canal is None or l.canal == canal)
            ]

    def tem_ligacoes(self, unidade_id: int) -> bool:
        return bool(self.ligacoes(unidade_id))

    def limpar(self) -> None:
        with self._trinco:
            self._ligacoes.clear()

    def enviar(self, ligacao: Ligacao, mensagem: dict) -> None:
        """Envia de qualquer thread para o loop da ligacao. Se falhar, esquece-a."""
        try:
            corrente = asyncio.get_running_loop()
        except RuntimeError:
            corrente = None
        if corrente is ligacao.loop:
            corrente.create_task(self._enviar_async(ligacao, mensagem))
            return
        futuro = asyncio.run_coroutine_threadsafe(ligacao.ws.send_json(mensagem), ligacao.loop)
        try:
            futuro.result(timeout=TIMEOUT_ENVIO_S)
        except Exception:  # noqa: BLE001 - cliente que caiu
            self.remover(ligacao)

    async def _enviar_async(self, ligacao: Ligacao, mensagem: dict) -> None:
        try:
            await ligacao.ws.send_json(mensagem)
        except Exception:  # noqa: BLE001
            self.remover(ligacao)


gestor = Gestor()


# --- Envelope e envio ------------------------------------------------------------------


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def envelope(evento: EventoTempoReal, dados: dict) -> dict:
    return {"evento": EventoTempoReal(evento).value, "dados": dados, "em": _iso(relogio.agora())}


def _publicar(
    unidade_id: int,
    evento: EventoTempoReal,
    *,
    hospital: dict | None = None,
    sala: dict | None = None,
    utente: Callable[[Ligacao], dict | None] | None = None,
) -> None:
    """Envia a cada canal o seu payload. None = esse canal nao recebe o evento."""
    for ligacao in gestor.ligacoes(unidade_id):
        if ligacao.canal == CanalWS.hospital:
            dados = hospital
        elif ligacao.canal == CanalWS.sala:
            dados = sala
        else:
            dados = utente(ligacao) if utente else None
        if dados is not None:
            gestor.enviar(ligacao, envelope(evento, dados))


def _seguro(funcao: Callable) -> Callable:
    """Publicar nunca faz falhar o pedido: o commit ja foi feito."""

    def envolvida(*args, **kwargs):
        try:
            return funcao(*args, **kwargs)
        except Exception:  # noqa: BLE001
            log.exception("falha a publicar evento em tempo real")

    envolvida.__name__ = funcao.__name__
    envolvida.__doc__ = funcao.__doc__
    return envolvida


# --- Payloads -------------------------------------------------------------------------


def _consultorios(db: Session, episodio_ids: list[int]) -> dict[int, str | None]:
    if not episodio_ids:
        return {}
    linhas = db.execute(
        select(models.Atendimento.episodio_id, models.Atendimento.consultorio).where(
            models.Atendimento.episodio_id.in_(episodio_ids)
        )
    ).all()
    return dict(linhas)


def _lugar_hospital(lugar: episodios.LugarNaFila) -> dict:
    ep = lugar.episodio
    return {
        "episodio_id": ep.id,
        "senha": ep.senha,
        "prioridade": ep.triagem.prioridade if ep.triagem else None,
        "grupo_prioritario": ep.grupo_prioritario,
        "posicao": lugar.posicao,
        "hora_limite": _iso(lugar.item.hora_limite) if ep.triagem else None,
        "minutos_estimados": lugar.minutos_estimados,
        "hora_estimada": _iso(lugar.hora_estimada),
    }


def _sala(senha: str, consultorio: str | None, estado: str) -> dict:
    """O UNICO formato que a sala recebe: senha, consultorio e estado."""
    return {"senha": senha, "consultorio": consultorio, "estado": estado}


@_seguro
def fila_actualizada(db: Session, unidade_id: int) -> None:
    """FilaActualizada para os tres canais, cada um com o seu payload."""
    if not gestor.tem_ligacoes(unidade_id):
        return
    fila = episodios.fila_da_unidade(db, unidade_id)

    em_consulta = db.execute(
        select(models.Episodio).where(
            models.Episodio.unidade_id == unidade_id,
            models.Episodio.estado.in_(
                [EstadoEpisodio.chamado.value, EstadoEpisodio.em_atendimento.value]
            ),
        )
    ).scalars().all()
    consultorios = _consultorios(db, [e.id for e in em_consulta])

    hospital = {
        "unidade_id": unidade_id,
        "normal": [_lugar_hospital(l) for l in fila.normal],
        "rapido": [_lugar_hospital(l) for l in fila.rapido],
        "triagem": [{"episodio_id": e.id, "senha": e.senha} for e in fila.triagem],
    }
    sala = {
        "senhas": [_sala(e.senha, consultorios.get(e.id), e.estado) for e in em_consulta]
        + [_sala(l.episodio.senha, None, l.episodio.estado) for l in (*fila.normal, *fila.rapido)]
        + [_sala(e.senha, None, e.estado) for e in fila.triagem]
    }

    ligados = [l.episodio_id for l in gestor.ligacoes(unidade_id, CanalWS.utente)]
    proprios = (
        {
            e.id: e
            for e in db.execute(
                select(models.Episodio).where(models.Episodio.id.in_(ligados))
            ).scalars()
        }
        if ligados
        else {}
    )

    def utente(ligacao: Ligacao) -> dict | None:
        ep = proprios.get(ligacao.episodio_id)
        if ep is None:
            return None
        lugar = episodios.lugar_de(fila, ep.id)
        return {
            "senha": ep.senha,
            "estado": ep.estado,
            "posicao": lugar.posicao if lugar else None,
            "minutos_estimados": lugar.minutos_estimados if lugar else None,
            "hora_estimada": _iso(lugar.hora_estimada) if lugar else None,
        }

    _publicar(unidade_id, EventoTempoReal.FilaActualizada, hospital=hospital, sala=sala, utente=utente)


@_seguro
def utente_chamado(db: Session, episodio: models.Episodio) -> None:
    """UtenteChamado: a sala mostra a senha e o consultorio; o utente e avisado."""
    if not gestor.tem_ligacoes(episodio.unidade_id):
        return
    consultorio = _consultorios(db, [episodio.id]).get(episodio.id)
    dados_sala = _sala(episodio.senha, consultorio, episodio.estado)
    _publicar(
        episodio.unidade_id,
        EventoTempoReal.UtenteChamado,
        hospital={"episodio_id": episodio.id, **dados_sala},
        sala=dados_sala,
        utente=lambda l: dados_sala if l.episodio_id == episodio.id else None,
    )


@_seguro
def alerta_urgente(episodio: models.Episodio, prioridade: Prioridade | str) -> None:
    """AlertaUrgente (so hospital): triagem vermelha ou laranja."""
    prioridade = Prioridade(prioridade)
    if prioridade not in PRIORIDADES_URGENTES:
        return
    _publicar(
        episodio.unidade_id,
        EventoTempoReal.AlertaUrgente,
        hospital={"episodio_id": episodio.id, "senha": episodio.senha, "prioridade": prioridade.value},
    )


@_seguro
def aviso_enfermeiro(episodio: models.Episodio, motivo: str) -> None:
    """AlertaUrgente (so hospital) com `motivo`: sinal de perigo no balcao, utente
    que piorou ou reavaliacao pedida pela direccao. Sem nome: so a senha."""
    _publicar(
        episodio.unidade_id,
        EventoTempoReal.AlertaUrgente,
        hospital={
            "episodio_id": episodio.id,
            "senha": episodio.senha,
            "prioridade": episodio.triagem.prioridade if episodio.triagem else None,
            "motivo": str(motivo),
        },
    )


@_seguro
def resultado_pronto(db: Session, exame: models.Exame) -> None:
    """ResultadoPronto (so hospital). O resultado em si nao vai no evento."""
    ep = db.get(models.Episodio, exame.episodio_id)
    _publicar(
        ep.unidade_id,
        EventoTempoReal.ResultadoPronto,
        hospital={"exame_id": exame.id, "episodio_id": ep.id, "senha": ep.senha, "tipo": exame.tipo},
    )
