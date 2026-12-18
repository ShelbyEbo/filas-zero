"""Pre-triagem: sinais de perigo e encaminhamento (seccao 5.6).

- Le config/sinais_perigo.json e config/perguntas_pretriagem.json: a mesma
  lista para web, WhatsApp e USSD.
- Qualquer sinal de perigo devolve `resultado: urgencia` e interrompe o fluxo
  (as outras respostas deixam de contar).
- Nunca devolve «fique em casa». Febre recomenda sempre teste de malaria.
- Devolve `nivel_cuidado`: `urgencia`, `hospital` (alguma opcao escolhida
  pede hospital) ou `posto` (caso simples, para a unidade de Nivel 1).
- O sistema nunca diagnostica: so encaminha.

`avaliar(...)` e pura (recebe a configuracao); os carregadores so leem
ficheiros. Codigos desconhecidos levantam RegraNegocio (400), para que nenhum
canal perca um sinal de perigo em silencio.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.enums import NivelCuidado, ResultadoPreTriagem
from app.erros import RegraNegocio

_CONFIG = Path(__file__).resolve().parents[2] / "config"

# Regra fixa da seccao 5.6: com febre, recomenda-se sempre o teste de malaria.
SINTOMA_FEBRE = "febre"
RECOMENDACAO_MALARIA = "teste_malaria"


@dataclass(frozen=True)
class Avaliacao:
    resultado: ResultadoPreTriagem
    nivel_cuidado: NivelCuidado
    sinais_perigo: list[str] = field(default_factory=list)
    sintomas: list[str] = field(default_factory=list)
    recomendacoes: list[dict] = field(default_factory=list)  # [{"codigo", "texto"}]


# --- Configuracao -------------------------------------------------------------


@lru_cache(maxsize=1)
def carregar_sinais() -> dict:
    with open(_CONFIG / "sinais_perigo.json", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def carregar_perguntas() -> dict:
    with open(_CONFIG / "perguntas_pretriagem.json", encoding="utf-8") as f:
        return json.load(f)


def codigos_sinais(config_sinais: dict) -> list[str]:
    return [s["codigo"] for s in config_sinais["sinais"]]


def e_sinal_perigo(codigo: str, config_sinais: dict | None = None) -> bool:
    """Para os canais que perguntam um sinal de cada vez (USSD, WhatsApp)."""
    return codigo in codigos_sinais(config_sinais or carregar_sinais())


# --- Avaliacao ------------------------------------------------------------------


def _recomendacao(codigo: str, textos: dict) -> dict:
    return {"codigo": codigo, "texto": textos.get(codigo, "")}


def avaliar(
    *,
    sinais_perigo: Iterable[str],
    respostas: dict[str, str],
    config_sinais: dict,
    config_perguntas: dict,
) -> Avaliacao:
    """Respostas da pre-triagem -> urgencia ou marcar, mais nivel de cuidado."""
    conhecidos = set(codigos_sinais(config_sinais))
    sinais = list(dict.fromkeys(sinais_perigo))  # sem repetidos, pela ordem
    desconhecidos = [s for s in sinais if s not in conhecidos]
    if desconhecidos:
        raise RegraNegocio("sinal de perigo desconhecido", {"sinais": desconhecidos})

    textos = config_perguntas.get("recomendacoes", {})

    # Qualquer sinal de perigo interrompe: urgencia, sem mais perguntas.
    if sinais:
        return Avaliacao(
            resultado=ResultadoPreTriagem.urgencia,
            nivel_cuidado=NivelCuidado.urgencia,
            sinais_perigo=sinais,
            recomendacoes=[_recomendacao("urgencia", textos)],
        )

    perguntas = {p["codigo"]: p for p in config_perguntas["perguntas"]}
    hospital = False
    sintomas: list[str] = []
    codigos_rec: list[str] = []
    for pergunta, opcao_escolhida in respostas.items():
        if pergunta not in perguntas:
            raise RegraNegocio("pergunta desconhecida", {"pergunta": pergunta})
        opcoes = {o["codigo"]: o for o in perguntas[pergunta]["opcoes"]}
        if opcao_escolhida not in opcoes:
            raise RegraNegocio(
                "opcao desconhecida", {"pergunta": pergunta, "opcao": opcao_escolhida}
            )
        opcao = opcoes[opcao_escolhida]
        hospital = hospital or opcao.get("nivel") == NivelCuidado.hospital.value
        if opcao.get("sintoma"):
            sintomas.append(opcao["sintoma"])
        codigos_rec.extend(opcao.get("recomendacoes", []))

    if SINTOMA_FEBRE in sintomas and RECOMENDACAO_MALARIA not in codigos_rec:
        codigos_rec.append(RECOMENDACAO_MALARIA)

    codigos_rec = ["marcar", *dict.fromkeys(codigos_rec)]
    return Avaliacao(
        resultado=ResultadoPreTriagem.marcar,
        nivel_cuidado=NivelCuidado.hospital if hospital else NivelCuidado.posto,
        sintomas=sintomas,
        recomendacoes=[_recomendacao(c, textos) for c in codigos_rec],
    )


def avaliar_com_config(*, sinais_perigo: Iterable[str], respostas: dict[str, str]) -> Avaliacao:
    """O mesmo que avaliar(...), com a configuracao de config/."""
    return avaliar(
        sinais_perigo=sinais_perigo,
        respostas=respostas,
        config_sinais=carregar_sinais(),
        config_perguntas=carregar_perguntas(),
    )
