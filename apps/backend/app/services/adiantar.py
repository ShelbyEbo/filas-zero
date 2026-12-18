"""«Da Tempo»: sugere pedir um exame logo na triagem (seccao 5.3). Puro.

Nao importa models nem database. Sugere quando

    tempo_espera >= duracao_teste + margem,   tempo_espera = hora_estimada - agora

- Nunca sugere para vermelho ou laranja (essas prioridades nao esperam).
- So para exames configurados em config/regras_clinicas.yaml (seccao `exames`).
- Nao sugere se ja houver exame pedido para o episodio.
- E sempre uma sugestao: quem pede e o enfermeiro, e o pedido fica na auditoria.

Os exames, duracoes e margens sao valores clinicos "a validar com
profissional de saude" e vem sempre de config/, nunca fixos no codigo.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import yaml

from app.enums import Prioridade

_SEM_SUGESTAO = (Prioridade.vermelho, Prioridade.laranja)

_REGRAS_CLINICAS = Path(__file__).resolve().parents[2] / "config" / "regras_clinicas.yaml"


@dataclass(frozen=True)
class Sugestao:
    """Um exame que o sistema sugere ao enfermeiro (nunca pede sozinho)."""

    exame: str
    sintoma: str
    duracao_min: int
    margem_min: int
    tempo_espera_min: float


def tempo_espera_min(hora_estimada: datetime | None, agora: datetime) -> float | None:
    """Minutos ate a hora estimada de atendimento. None se nao ha estimativa."""
    if hora_estimada is None:
        return None
    return (hora_estimada - agora).total_seconds() / 60


def sugerir(
    *,
    prioridade: Prioridade,
    sintomas: Iterable[str],
    hora_estimada: datetime | None,
    agora: datetime,
    exames_config: dict,
    exames_pedidos: Iterable[str] = (),
) -> list[Sugestao]:
    """Devolve os exames a sugerir na triagem (lista vazia se nenhum).

    `exames_config` e a seccao `exames` de regras_clinicas.yaml:
        {"malaria": {"sintoma": "febre", "duracao_min": 20, "margem_min": 5}}
    `agora` vem sempre de services/relogio.agora(), passado por quem chama.
    """
    if Prioridade(prioridade) in _SEM_SUGESTAO:
        return []
    if any(True for _ in exames_pedidos):
        return []

    espera = tempo_espera_min(hora_estimada, agora)
    if espera is None:
        return []

    presentes = {s.strip().lower() for s in sintomas}
    sugestoes: list[Sugestao] = []
    for exame, regra in exames_config.items():
        sintoma = str(regra["sintoma"]).lower()
        if sintoma not in presentes:
            continue
        duracao = int(regra["duracao_min"])
        margem = int(regra["margem_min"])
        if espera >= duracao + margem:
            sugestoes.append(
                Sugestao(
                    exame=exame,
                    sintoma=sintoma,
                    duracao_min=duracao,
                    margem_min=margem,
                    tempo_espera_min=espera,
                )
            )
    return sugestoes


@lru_cache(maxsize=1)
def carregar_exames(caminho: Path = _REGRAS_CLINICAS) -> dict:
    """Le a seccao `exames` de regras_clinicas.yaml (so ficheiro, sem base de dados)."""
    with open(caminho, encoding="utf-8") as f:
        regras = yaml.safe_load(f) or {}
    return regras.get("exames", {}) or {}
