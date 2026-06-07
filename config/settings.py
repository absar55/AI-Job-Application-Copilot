"""Application configuration from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    google_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    # Use gemini-embedding-001 (stable). Legacy models/embedding-001 is deprecated.
    gemini_embedding_model: str = "gemini-embedding-001"
    chroma_persist_dir: Path = Path("./data/chroma")
    upload_dir: Path = Path("./data/uploads")
    applications_db: Path = Path("./data/applications.json")
    memory_dir: Path = Path("./data/memory")
    documents_dir: Path = Path("./data/documents")
    log_level: str = "INFO"

    @property
    def api_key_set(self) -> bool:
        return bool(self.google_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
