"""Motor da fila: o coracao do projecto. Funcoes puras, sem base de dados.

Toda a ordenacao e os tempos vivem aqui, testaveis sozinhos (regra de ouro 7).
Os tempos-alvo vem sempre de config/regras_clinicas.yaml (seccao 4/5), nunca
fixos no codigo. Vermelho e laranja nunca esperam por ninguem (regra 8).

Ordem da fila clinica (circuito `normal`), seccao 5.1:
  1. vermelho: (0, hora_triagem, id)
  2. laranja:  (1, hora_triagem, id)
  3. amarelo/verde/azul: (2, hora_limite, inicio_espera, id)

O circuito `rapido` tem fila propria, por hora_chegada.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.enums import Circuito, Origem, Prioridade

# Prioridades ordenadas por hora de triagem (prioridade fixa, nao por limite).
_POR_TRIAGEM = (Prioridade.vermelho, Prioridade.laranja)


@dataclass
class ItemFila:
    """Um episodio tal como o motor da fila precisa de o ver.

    Campos ja calculados (inicio_espera, hora_limite) para manter a
    ordenacao simples e pura.
    """

    id: int
    prioridade: Prioridade
    inicio_espera: datetime
    hora_limite: datetime | None = None
    hora_triagem: datetime | None = None
    circuito: Circuito = Circuito.normal
    hora_chegada: datetime | None = None


def tempo_alvo(prioridade: Prioridade, tempos_alvo: dict) -> int:
    """Minutos-alvo para a prioridade, lidos de config. Vermelho = 0 (imediato)."""
    if prioridade == Prioridade.vermelho:
        return 0
    return int(tempos_alvo[prioridade.value])


def inicio_espera(
    origem: Origem, hora_chegada: datetime, hora_marcada: datetime | None = None
) -> datetime:
    """Inicio da contagem da espera (seccao 2 / 5.1).

    marcado    -> a mais tardia entre hora_marcada e hora_chegada;
    espontaneo -> hora_chegada.
    """
    if origem == Origem.marcado and hora_marcada is not None:
        return max(hora_marcada, hora_chegada)
    return hora_chegada


def hora_limite(
    prioridade: Prioridade,
    inicio: datetime,
    tempos_alvo: dict,
    reducao_min: int = 0,
) -> datetime:
    """inicio + tempo_alvo - reducao (se grupo prioritario)."""
    alvo = tempo_alvo(prioridade, tempos_alvo)
    return inicio + timedelta(minutes=alvo - reducao_min)


def construir_item(
    *,
    id: int,
    prioridade: Prioridade,
    origem: Origem,
    hora_chegada: datetime,
    hora_marcada: datetime | None = None,
    hora_triagem: datetime | None = None,
    tempos_alvo: dict,
    reducao_min: int = 0,
    circuito: Circuito = Circuito.normal,
) -> ItemFila:
    """Constroi um ItemFila calculando inicio_espera e hora_limite."""
    inicio = inicio_espera(origem, hora_chegada, hora_marcada)
    limite = hora_limite(prioridade, inicio, tempos_alvo, reducao_min)
    return ItemFila(
        id=id,
        prioridade=prioridade,
        inicio_espera=inicio,
        hora_limite=limite,
        hora_triagem=hora_triagem,
        circuito=circuito,
        hora_chegada=hora_chegada,
    )


def _chave_ordenacao(item: ItemFila) -> tuple:
    """Chave de ordenacao da seccao 5.1."""
    if item.prioridade == Prioridade.vermelho:
        rank = 0
    elif item.prioridade == Prioridade.laranja:
        rank = 1
    else:
        rank = 2

    if item.prioridade in _POR_TRIAGEM:
        # Prioridade fixa, por hora de triagem e depois id.
        marco = item.hora_triagem or item.inicio_espera
        return (rank, marco, marco, item.id)

    # amarelo/verde/azul: por hora-limite, depois inicio de espera, depois id.
    if item.hora_limite is None:
        raise ValueError(f"ItemFila {item.id} sem hora_limite")
    return (rank, item.hora_limite, item.inicio_espera, item.id)


def ordenar(itens: list[ItemFila]) -> list[ItemFila]:
    """Ordena a fila clinica (circuito `normal`) pela chave da seccao 5.1."""
    return sorted(itens, key=_chave_ordenacao)


def ordenar_rapido(itens: list[ItemFila]) -> list[ItemFila]:
    """Fila do circuito `rapido`: por hora de chegada e depois id."""
    return sorted(itens, key=lambda i: (i.hora_chegada or i.inicio_espera, i.id))


def estimar_hora(
    pessoas_a_frente: int, duracao_media_min: float, medicos_activos: int
) -> int | None:
    """Minutos estimados de espera (seccao 5.2).

    pessoas * duracao / medicos, arredondado para cima ao minuto.
    Sem medicos activos devolve None (sem estimativa).
    """
    if medicos_activos <= 0:
        return None
    return math.ceil(pessoas_a_frente * duracao_media_min / medicos_activos)
