"""Leitura das variaveis de ambiente (.env).

Defaults de desenvolvimento garantem que importar o modulo nunca falha,
mesmo sem .env, para os testes puros (relogio, motor da fila).
"""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

# Chave Fernet valida para desenvolvimento (32 bytes '0' em base64 url-safe).
# Em producao vem sempre do .env.
_DEV_FERNET_KEY = "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="


class Definicoes(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Base de dados (Supabase / PostgreSQL). None permite importar sem ligar.
    DATABASE_URL: str | None = None

    # Seguranca
    JWT_SECRET: str = "dev-jwt-secret-trocar-em-producao"
    JWT_EXPIRA_HORAS: int = 8
    ENCRYPTION_KEY: str = _DEV_FERNET_KEY
    HASH_KEY: str = "dev-hash-key-trocar-em-producao"

    # Modos
    DEMO_MODE: bool = False
    # Semanas de movimento passado que o seed cria (para a previsao e o painel de
    # ontem terem dados na demonstracao). 0 desliga.
    SEED_HISTORICO_SEMANAS: int = 8
    CANAL_MODO: str = "simulador"  # simulador | real

    # Canais externos (vazios em modo simulador)
    WHATSAPP_TOKEN: str = ""
    WHATSAPP_PHONE_ID: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""
    USSD_SHARED_SECRET: str = ""


definicoes = Definicoes()


# --- config/regras_clinicas.yaml ---------------------------------------------
# Valores clinicos editaveis sem mexer em Python, todos "a validar com
# profissional de saude": tempos-alvo, reducao de grupo, idade de idoso,
# tolerancia e exames do "Da Tempo".

PASTA_CONFIG = Path(__file__).resolve().parents[1] / "config"


@lru_cache(maxsize=1)
def regras_clinicas() -> dict:
    with open(PASTA_CONFIG / "regras_clinicas.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
