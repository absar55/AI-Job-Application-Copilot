"""Evaluate user answers during mock interviews."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel

from models.schemas import InterviewEvaluation, InterviewQuestion
from prompts.interview_eval_prompt import build_eval_messages, parse_eval_response
from services.document_store import DocumentStore

logger = logging.getLogger(__name__)


class InterviewEvaluatorTool:
    def __init__(self, llm: BaseChatModel, document_store: DocumentStore) -> None:
        self._llm = llm
        self._store = document_store

    def evaluate(
        self,
        *,
        role: str,
        company: str,
        question: InterviewQuestion,
        answer: str,
        user_id: str = "default",
    ) -> InterviewEvaluation:
        resume_summary = self._store.get_resume_summary(user_id)
        jd = self._store.get_job_description(user_id)
        jd_summary = jd.model_dump_json()[:2000] if jd else ""
        messages = build_eval_messages(
            role=role,
            company=company,
            question=question,
            answer=answer,
            resume_summary=resume_summary,
            jd_summary=jd_summary,
        )
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        result = parse_eval_response(raw)
        logger.info(
            "interview eval user=%s score=%.1f category=%s",
            user_id,
            result.overall_score,
            question.category,
        )
        return result
