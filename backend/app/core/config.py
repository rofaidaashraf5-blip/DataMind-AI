"""Application configuration.

Every secret and provider switch is read from the environment (see .env.example).
Nothing here reads a key from disk or from the frontend.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DataMind AI"
    environment: str = "development"
    api_prefix: str = "/api"

    # --- LLM provider -------------------------------------------------------
    # gemini | openai | groq | local  ("local" = deterministic planner, no key)
    llm_provider: str = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    llm_timeout_seconds: float = 60.0
    llm_max_rounds: int = 2

    # --- Embeddings / RAG ---------------------------------------------------
    # auto | gemini | openai | hashing   ("hashing" = offline deterministic)
    embedding_provider: str = "auto"
    embedding_dim: int = 512

    # --- Storage ------------------------------------------------------------
    data_dir: Path = Path(os.environ.get("DATAMIND_DATA_DIR", "data"))
    database_url: str | None = None  # defaults to sqlite under data_dir
    max_upload_mb: int = 25
    max_rows: int = 500_000
    allowed_extensions: tuple[str, ...] = (".csv", ".xlsx", ".xls", ".json")

    # --- Sandbox ------------------------------------------------------------
    python_timeout_seconds: int = 15
    python_memory_mb: int = 1024
    python_max_output_chars: int = 20_000

    # --- Web ----------------------------------------------------------------
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'datamind.db').as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def provider_key(self, provider: str | None = None) -> str | None:
        provider = (provider or self.llm_provider).lower()
        return {
            "gemini": self.gemini_api_key,
            "openai": self.openai_api_key,
            "groq": self.groq_api_key,
            "local": None,
        }.get(provider)

    def ensure_dirs(self) -> None:
        (self.data_dir / "datasets").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "reports").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "documents").mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
