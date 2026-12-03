"""Configuration centralisée, lue depuis les variables d'environnement et `.env`."""

from __future__ import annotations

import os
from collections.abc import Mapping, MutableMapping
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- LLM ---
    anthropic_api_key: SecretStr | None = None
    llm_provider: str = "anthropic"
    llm_model: str = "claude-haiku-5-5"
    llm_effort: str = "low"
    llm_max_tokens: int = 800
    # Explicite pour ne pas hériter d'un ANTHROPIC_BASE_URL global (proxy, outil local…).
    llm_base_url: str = "https://api.anthropic.com"

    # --- Recherche ---
    embedding_model: str = "intfloat/multilingual-e5-small"
    top_k: int = 6
    max_top_k: int = 8
    rrf_k: int = 60
    channel_candidates: int = 30

    # --- Chemins ---
    chunks_path: Path = PROJECT_ROOT / "data/processed/cs25_chunks.jsonl"
    index_dir: Path = PROJECT_ROOT / "data/index"
    models_dir: Path = PROJECT_ROOT / "models"
    logs_path: Path = PROJECT_ROOT / "logs/queries.jsonl"
    demo_cache_path: Path = PROJECT_ROOT / "data/demo_cache.json"

    # --- Corpus ---
    corpus_version: str = "EASA CS-25 Amendment 27 - Easy Access Rules (janvier 2023)"

    # --- Démo publique ---
    demo_max_questions_per_session: int = 10
    demo_max_questions_per_hour: int = 100
    demo_max_question_chars: int = 500
    demo_rate_db: Path = PROJECT_ROOT / "logs/rate_limit.sqlite"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def apply_secrets(secrets: Mapping, environ: MutableMapping[str, str] | None = None) -> list[str]:
    """Copie les secrets de premier niveau (ex. `st.secrets`) dans l'environnement.

    Une variable déjà définie dans l'environnement est prioritaire. Renvoie les noms
    copiés (jamais les valeurs). À appeler avant le premier `get_settings()`.
    """
    env = os.environ if environ is None else environ
    copied = []
    for key, value in secrets.items():
        if isinstance(value, str | int | float | bool) and key.upper() not in env:
            env[key.upper()] = str(value)
            copied.append(key.upper())
    return copied
