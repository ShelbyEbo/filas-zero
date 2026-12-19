"""Perfis de unidade (fase 13): que modulos tem cada nivel (config/perfis_unidade.yaml).

`unidades.modulos` sobrepoe o perfil do nivel, modulo a modulo. Cortavel: sem o
ficheiro ou sem o nivel, tudo funciona como no nivel 2.
"""

from __future__ import annotations

from functools import lru_cache

import yaml

from app import models
from app.config import PASTA_CONFIG
from app.erros import RegraNegocio

NIVEL_PADRAO = 2
MODULOS = ("marcacao", "exames", "dar_tempo")


@lru_cache(maxsize=1)
def config() -> dict:
    try:
        with open(PASTA_CONFIG / "perfis_unidade.yaml", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def _perfil(nivel: int) -> dict:
    niveis = {int(k): v for k, v in (config().get("niveis") or {}).items()}
    return niveis.get(nivel) or niveis.get(NIVEL_PADRAO) or {}


def nome_do_nivel(nivel: int) -> str | None:
    return _perfil(nivel).get("nome")


def modulos(unidade: models.Unidade) -> dict[str, bool]:
    """Os modulos da unidade: o perfil do nivel, com as excepcoes da propria unidade."""
    base = _perfil(unidade.nivel).get("modulos") or {}
    proprios = unidade.modulos or {}
    resultado = {m: bool(proprios.get(m, base.get(m, True))) for m in MODULOS}
    # Sem laboratorio nao ha «Da Tempo»: ele so sugere exames.
    resultado["dar_tempo"] = resultado["dar_tempo"] and resultado["exames"]
    return resultado


def tem(unidade: models.Unidade, modulo: str) -> bool:
    return modulos(unidade)[modulo]


def exigir(unidade: models.Unidade, modulo: str) -> None:
    if not tem(unidade, modulo):
        raise RegraNegocio(
            "esta unidade nao tem este servico", {"modulo": modulo, "nivel": unidade.nivel}
        )
