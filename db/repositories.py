"""SQLite repositories — all queries scoped by user_id."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from db.connection import get_connection
from models.schemas import (
    ApplicationRecord,
    CareerProfile,
    CoverLetter,
    InterviewPrep,
    JobDescriptionData,
    ResumeData,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


class CareerProfileRepository:
    def get(self, user_id: str) -> CareerProfile:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT data_json FROM career_profiles WHERE user_id = ?", (user_id,)
            ).fetchone()
        if row:
            return CareerProfile.model_validate(json.loads(row["data_json"]))
        return CareerProfile(user_id=user_id)

    def save(self, profile: CareerProfile) -> CareerProfile:
        profile.last_updated = datetime.now(UTC)
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO career_profiles (user_id, data_json, updated_at)
                   VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET data_json=excluded.data_json,
                   updated_at=excluded.updated_at""",
                (profile.user_id, profile.model_dump_json(), _now()),
            )
        return profile


class ResumeRepository:
    def save(self, user_id: str, data: ResumeData, raw_text: str | None = None) -> None:
        raw = raw_text or data.raw_text or ""
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO resumes (user_id, structured_json, raw_text, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET structured_json=excluded.structured_json,
                   raw_text=excluded.raw_text, updated_at=excluded.updated_at""",
                (user_id, data.model_dump_json(), raw, _now()),
            )

    def get(self, user_id: str) -> tuple[ResumeData | None, str]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT structured_json, raw_text FROM resumes WHERE user_id = ?", (user_id,)
            ).fetchone()
        if not row:
            return None, ""
        return ResumeData.model_validate(json.loads(row["structured_json"])), row["raw_text"] or ""


class JobDescriptionRepository:
    def save(self, user_id: str, data: JobDescriptionData, raw_text: str | None = None) -> None:
        raw = raw_text or data.raw_text or ""
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO job_descriptions (user_id, structured_json, raw_text, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET structured_json=excluded.structured_json,
                   raw_text=excluded.raw_text, updated_at=excluded.updated_at""",
                (user_id, data.model_dump_json(), raw, _now()),
            )

    def get(self, user_id: str) -> tuple[JobDescriptionData | None, str]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT structured_json, raw_text FROM job_descriptions WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return None, ""
        return JobDescriptionData.model_validate(json.loads(row["structured_json"])), row["raw_text"] or ""


class ConversationRepository:
    def ensure_session(self, session_id: str, user_id: str) -> None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT session_id FROM conversation_sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            if not row:
                now = _now()
                conn.execute(
                    """INSERT INTO conversation_sessions
                       (session_id, user_id, summary, created_at, updated_at)
                       VALUES (?, ?, '', ?, ?)""",
                    (session_id, user_id, now, now),
                )

    def add_message(self, session_id: str, user_id: str, role: str, content: str) -> None:
        self.ensure_session(session_id, user_id)
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO conversation_messages
                   (session_id, user_id, role, content, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (session_id, user_id, role, content, _now()),
            )
            conn.execute(
                "UPDATE conversation_sessions SET updated_at = ? WHERE session_id = ?",
                (_now(), session_id),
            )

    def get_messages(self, session_id: str, user_id: str, limit: int = 60) -> list[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT role, content, created_at FROM conversation_messages
                   WHERE session_id = ? AND user_id = ?
                   ORDER BY id ASC LIMIT ?""",
                (session_id, user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_summary(self, session_id: str) -> str:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT summary FROM conversation_sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
        return row["summary"] if row else ""

    def set_summary(self, session_id: str, summary: str) -> None:
        with get_connection() as conn:
            conn.execute(
                "UPDATE conversation_sessions SET summary = ?, updated_at = ? WHERE session_id = ?",
                (summary, _now(), session_id),
            )

    def list_sessions(self, user_id: str) -> list[str]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT session_id FROM conversation_sessions WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return [r["session_id"] for r in rows]


class ApplicationRepository:
    def save_all(self, user_id: str, records: list[ApplicationRecord]) -> None:
        with get_connection() as conn:
            conn.execute("DELETE FROM applications WHERE user_id = ?", (user_id,))
            for r in records:
                conn.execute(
                    """INSERT INTO applications (id, user_id, data_json, updated_at)
                       VALUES (?, ?, ?, ?)""",
                    (r.id, user_id, r.model_dump_json(), _now()),
                )

    def load_all(self, user_id: str) -> list[ApplicationRecord]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT data_json FROM applications WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return [ApplicationRecord.model_validate(json.loads(r["data_json"])) for r in rows]

    def upsert(self, record: ApplicationRecord) -> ApplicationRecord:
        record.updated_at = datetime.now(UTC)
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO applications (id, user_id, data_json, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET data_json=excluded.data_json,
                   updated_at=excluded.updated_at""",
                (record.id, record.user_id, record.model_dump_json(), _now()),
            )
        return record

    def delete(self, user_id: str, application_id: str) -> None:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM applications WHERE user_id = ? AND id = ?",
                (user_id, application_id),
            )


class CoverLetterRepository:
    def save(self, user_id: str, letter: CoverLetter) -> str:
        letter_id = str(uuid4())
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO cover_letters (id, user_id, data_json, created_at)
                   VALUES (?, ?, ?, ?)""",
                (letter_id, user_id, letter.model_dump_json(), _now()),
            )
        return letter_id

    def list_for_user(self, user_id: str, limit: int = 20) -> list[CoverLetter]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT data_json FROM cover_letters WHERE user_id = ?
                   ORDER BY created_at DESC LIMIT ?""",
                (user_id, limit),
            ).fetchall()
        return [CoverLetter.model_validate(json.loads(r["data_json"])) for r in rows]


class InterviewRepository:
    def create_session(
        self,
        user_id: str,
        role: str,
        company: str,
        prep: InterviewPrep,
    ) -> str:
        session_id = str(uuid4())
        now = _now()
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO interview_sessions
                   (id, user_id, role, company, status, questions_json, current_index,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'active', ?, 0, ?, ?)""",
                (session_id, user_id, role, company, prep.model_dump_json(), now, now),
            )
        return session_id

    def get_session(self, session_id: str, user_id: str) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM interview_sessions WHERE id = ? AND user_id = ?",
                (session_id, user_id),
            ).fetchone()
        return dict(row) if row else None

    def update_index(self, session_id: str, index: int, status: str = "active") -> None:
        with get_connection() as conn:
            conn.execute(
                """UPDATE interview_sessions SET current_index = ?, status = ?,
                   updated_at = ? WHERE id = ?""",
                (index, status, _now(), session_id),
            )

    def save_turn(
        self,
        session_id: str,
        user_id: str,
        turn_index: int,
        question: dict,
        user_answer: str = "",
        evaluation: dict | None = None,
    ) -> None:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO interview_turns
                   (session_id, user_id, question_json, user_answer, evaluation_json,
                    turn_index, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    user_id,
                    json.dumps(question),
                    user_answer,
                    json.dumps(evaluation) if evaluation else None,
                    turn_index,
                    _now(),
                ),
            )

    def update_turn_answer(
        self, session_id: str, turn_index: int, user_answer: str, evaluation: dict
    ) -> None:
        with get_connection() as conn:
            conn.execute(
                """UPDATE interview_turns SET user_answer = ?, evaluation_json = ?
                   WHERE session_id = ? AND turn_index = ?""",
                (user_answer, json.dumps(evaluation), session_id, turn_index),
            )

    def list_sessions(self, user_id: str) -> list[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT id, role, company, status, current_index, created_at, updated_at
                   FROM interview_sessions WHERE user_id = ? ORDER BY updated_at DESC""",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_turns(self, session_id: str, user_id: str) -> list[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT * FROM interview_turns WHERE session_id = ? AND user_id = ?
                   ORDER BY turn_index ASC""",
                (session_id, user_id),
            ).fetchall()
        return [dict(r) for r in rows]
