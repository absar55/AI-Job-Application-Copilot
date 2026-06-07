"""Test fixtures with isolated SQLite per test."""

from __future__ import annotations

import pytest

from config.settings import Settings, get_settings


@pytest.fixture
def isolated_settings(tmp_path, monkeypatch):
    """Point memory_dir (and thus copilot.db) at a temp directory."""
    import db.connection as db_conn

    db_conn._initialized = False
    get_settings.cache_clear()

    settings = Settings(
        memory_dir=tmp_path / "memory",
        upload_dir=tmp_path / "uploads",
        chroma_persist_dir=tmp_path / "chroma",
        google_api_key="test-key",
    )

    def _get_settings():
        return settings

    monkeypatch.setattr("config.settings.get_settings", _get_settings)
    monkeypatch.setattr("db.connection.get_settings", _get_settings)

    from db.connection import init_db

    init_db(settings)
    return settings
