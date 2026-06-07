"""Interview coach tool."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel

from memory.conversation_memory import CareerProfileMemory
from models.schemas import InterviewPrep
from prompts.interview_prompt import build_interview_messages, parse_interview_response
from services.document_store import DocumentStore

logger = logging.getLogger(__name__)


class InterviewCoachTool:
    def __init__(self, llm: BaseChatModel, document_store: DocumentStore) -> None:
        self._llm = llm
        self._store = document_store

    def prepare(
        self,
        role: str = "",
        company: str = "",
        user_id: str = "default",
        user_context: str = "",
    ) -> InterviewPrep:
        if not role or not company:
            resolved_company, resolved_role = self._store.require_job_context(user_id)
            company = company or resolved_company
            role = role or resolved_role
        resume = self._store.get_resume(user_id)
        resume_summary = (
            resume.model_dump_json()[:3500] if resume else self._store.get_resume_summary(user_id)
        )
        jd = self._store.get_job_description(user_id)
        jd_summary = jd.model_dump_json()[:3500] if jd else "Not provided."
        career_profile = CareerProfileMemory(user_id).format_for_prompt()
        messages = build_interview_messages(
            role=role,
            company=company,
            resume_summary=resume_summary or "Not provided.",
            jd_summary=jd_summary,
            career_profile=career_profile,
            user_context=user_context,
        )
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        result = parse_interview_response(raw)
        logger.info("tool interview_coach role=%s company=%s", role, company)
        return result
