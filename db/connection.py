"""SQLite database connection and schema (multi-user MVP)."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from config.settings import Settings, get_settings

_lock = Lock()
_initialized = False

SCHEMA = """
CREATE TABLE IF NOT EXISTS career_profiles (
    user_id TEXT PRIMARY KEY,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conversation_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    summary TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON conversation_sessions(user_id);

CREATE TABLE IF NOT EXISTS conversation_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES conversation_sessions(session_id)
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON conversation_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_messages_user ON conversation_messages(user_id);

CREATE TABLE IF NOT EXISTS resumes (
    user_id TEXT PRIMARY KEY,
    structured_json TEXT NOT NULL,
    raw_text TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_descriptions (
    user_id TEXT PRIMARY KEY,
    structured_json TEXT NOT NULL,
    raw_text TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS applications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_applications_user ON applications(user_id);

CREATE TABLE IF NOT EXISTS cover_letters (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    data_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cover_letters_user ON cover_letters(user_id);

CREATE TABLE IF NOT EXISTS interview_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    company TEXT DEFAULT '',
    status TEXT DEFAULT 'active',
    questions_json TEXT NOT NULL,
    current_index INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_interview_user ON interview_sessions(user_id);

CREATE TABLE IF NOT EXISTS interview_turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    question_json TEXT NOT NULL,
    user_answer TEXT DEFAULT '',
    evaluation_json TEXT,
    turn_index INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id)
);
CREATE INDEX IF NOT EXISTS idx_turns_session ON interview_turns(session_id);
"""


def get_db_path(settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    return cfg.memory_dir.parent / "copilot.db"


def init_db(settings: Settings | None = None) -> None:
    global _initialized
    with _lock:
        if _initialized:
            return
        path = get_db_path(settings)
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path) as conn:
            conn.executescript(SCHEMA)
            conn.commit()
        _initialized = True


@contextmanager
def get_connection(settings: Settings | None = None):
    init_db(settings)
    path = get_db_path(settings)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
