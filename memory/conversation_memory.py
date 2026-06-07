"""Conversation history and career profile — SQLite per user_id."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from db.repositories import CareerProfileRepository, ConversationRepository
from models.schemas import CareerProfile, ChatMessage

logger = logging.getLogger(__name__)

DEFAULT_MAX_TURNS = 30


class ConversationMemory:
    """Per user_id + session_id chat history."""

    def __init__(
        self,
        session_id: str,
        user_id: str = "default",
        *,
        max_turns: int = DEFAULT_MAX_TURNS,
        persist_dir: Path | None = None,
    ) -> None:
        self.session_id = session_id
        self.user_id = user_id
        self.max_turns = max_turns
        self._repo = ConversationRepository()
        self._messages: list[ChatMessage] = []
        self._summary = ""
        self._load()

    @property
    def messages(self) -> list[ChatMessage]:
        return self._messages

    @property
    def summary(self) -> str:
        return self._summary

    def _load(self) -> None:
        self._repo.ensure_session(self.session_id, self.user_id)
        self._summary = self._repo.get_summary(self.session_id)
        rows = self._repo.get_messages(self.session_id, self.user_id, limit=self.max_turns * 2)
        self._messages = [
            ChatMessage(
                role=r["role"],
                content=r["content"],
                timestamp=datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
                if r.get("created_at")
                else datetime.now(UTC),
            )
            for r in rows
        ]

    def add_user_message(self, content: str) -> ChatMessage:
        return self._append("user", content)

    def add_assistant_message(self, content: str) -> ChatMessage:
        return self._append("assistant", content)

    def _append(self, role: str, content: str) -> ChatMessage:
        msg = ChatMessage(role=role, content=content.strip(), timestamp=datetime.now(UTC))
        self._messages.append(msg)
        self._trim_if_needed()
        self._repo.add_message(self.session_id, self.user_id, role, content.strip())
        return msg

    def _trim_if_needed(self) -> None:
        max_messages = self.max_turns * 2
        if len(self._messages) <= max_messages:
            return
        overflow = len(self._messages) - max_messages
        dropped = self._messages[:overflow]
        self._messages = self._messages[overflow:]
        snippet = " | ".join(f"{m.role}: {m.content[:200]}" for m in dropped[-6:])
        self._summary = f"{self._summary}\n[Earlier] {snippet}".strip()
        self._repo.set_summary(self.session_id, self._summary)

    def get_langchain_history(self) -> list[BaseMessage]:
        history: list[BaseMessage] = []
        for msg in self._messages:
            if msg.role == "user":
                history.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                history.append(AIMessage(content=msg.content))
        return history

    def set_summary(self, summary: str) -> None:
        self._summary = summary.strip()
        self._repo.set_summary(self.session_id, self._summary)


class CareerProfileMemory:
    """Career profile per user_id in SQLite."""

    def __init__(self, user_id: str = "default", *, persist_dir: Path | None = None) -> None:
        self.user_id = user_id
        self._repo = CareerProfileRepository()
        self._profile = self._repo.get(user_id)

    @property
    def profile(self) -> CareerProfile:
        return self._profile

    def save(self) -> None:
        self._repo.save(self._profile)

    def update(
        self,
        *,
        career_goals: list[str] | None = None,
        preferred_roles: list[str] | None = None,
        preferred_locations: list[str] | None = None,
        technologies: list[str] | None = None,
        skills: list[str] | None = None,
        resume_summary: str | None = None,
        full_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        latest_role: str | None = None,
        years_of_experience: float | None = None,
        education_summary: str | None = None,
        certifications: list[str] | None = None,
        target_company: str | None = None,
        target_role: str | None = None,
        learning_progress: list[str] | None = None,
        interview_history_count: int | None = None,
    ) -> CareerProfile:
        if career_goals is not None:
            self._profile.career_goals = self._merge_unique(self._profile.career_goals, career_goals)
        if preferred_roles is not None:
            self._profile.preferred_roles = self._merge_unique(
                self._profile.preferred_roles, preferred_roles
            )
        if preferred_locations is not None:
            self._profile.preferred_locations = self._merge_unique(
                self._profile.preferred_locations, preferred_locations
            )
        if technologies is not None:
            self._profile.technologies = self._merge_unique(self._profile.technologies, technologies)
        if skills is not None:
            self._profile.skills = self._merge_unique(self._profile.skills, skills)
        if certifications is not None:
            self._profile.certifications = self._merge_unique(
                self._profile.certifications, certifications
            )
        if learning_progress is not None:
            self._profile.learning_progress = self._merge_unique(
                self._profile.learning_progress, learning_progress
            )
        if resume_summary is not None and resume_summary.strip():
            self._profile.resume_summary = resume_summary.strip()
        if full_name is not None and full_name.strip():
            self._profile.full_name = full_name.strip()
        if email is not None and email.strip():
            self._profile.email = email.strip()
        if phone is not None and phone.strip():
            self._profile.phone = phone.strip()
        if latest_role is not None and latest_role.strip():
            self._profile.latest_role = latest_role.strip()
        if years_of_experience is not None:
            self._profile.years_of_experience = years_of_experience
        if education_summary is not None and education_summary.strip():
            self._profile.education_summary = education_summary.strip()
        if target_company is not None and target_company.strip():
            self._profile.target_company = target_company.strip()
        if target_role is not None and target_role.strip():
            self._profile.target_role = target_role.strip()
        if interview_history_count is not None:
            self._profile.interview_history_count = interview_history_count
        self.save()
        return self._profile

    @staticmethod
    def _merge_unique(existing: list[str], new_items: list[str]) -> list[str]:
        seen = {x.lower() for x in existing}
        merged = list(existing)
        for item in new_items:
            cleaned = item.strip()
            if cleaned and cleaned.lower() not in seen:
                merged.append(cleaned)
                seen.add(cleaned.lower())
        return merged

    def format_for_prompt(self) -> str:
        p = self._profile
        lines = [f"User ID: {p.user_id}"]
        if p.full_name:
            lines.append(f"Name: {p.full_name}")
        if p.latest_role:
            lines.append(f"Latest role: {p.latest_role}")
        lines.extend(
            [
                f"Career goals: {', '.join(p.career_goals) or 'None'}",
                f"Target: {p.target_role or '—'} @ {p.target_company or '—'}",
                f"Skills: {', '.join(p.skills[:25]) or 'None'}",
                f"Technologies: {', '.join(p.technologies[:25]) or 'None'}",
            ]
        )
        if p.resume_summary:
            lines.append(f"Summary: {p.resume_summary[:800]}")
        return "\n".join(lines)


class MemoryManager:
    def __init__(
        self,
        user_id: str = "default",
        session_id: str | None = None,
        *,
        persist_dir: Path | None = None,
        max_turns: int = DEFAULT_MAX_TURNS,
    ) -> None:
        self.user_id = user_id
        self.session_id = session_id or str(uuid4())
        self.conversation = ConversationMemory(
            self.session_id, user_id, max_turns=max_turns, persist_dir=persist_dir
        )
        self.career = CareerProfileMemory(user_id, persist_dir=persist_dir)

    def record_exchange(self, user_message: str, assistant_message: str) -> None:
        self.conversation.add_user_message(user_message)
        self.conversation.add_assistant_message(assistant_message)

    def get_agent_context(self) -> dict[str, str | list[BaseMessage]]:
        return {
            "user_id": self.user_id,
            "career_profile": self.career.format_for_prompt(),
            "conversation_summary": self.conversation.summary,
            "chat_history": self.conversation.get_langchain_history(),
        }


def create_memory_manager(
    user_id: str = "default",
    session_id: str | None = None,
    *,
    persist_dir: Path | None = None,
) -> MemoryManager:
    return MemoryManager(user_id=user_id, session_id=session_id, persist_dir=persist_dir)
