"""Match score tool: resume vs job description."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from models.schemas import JobDescriptionData, MatchAnalysis, ResumeData
from services.document_store import DocumentStore
from utils.json_parse import parse_llm_json

logger = logging.getLogger(__name__)

MATCH_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Compare resume and job description. Return JSON for MatchAnalysis: "
            "match_score (0-100), missing_skills[], matching_skills[], strengths[], "
            "weaknesses[], summary, recommendations[]. Be realistic and specific.",
        ),
        (
            "human",
            "Resume:\n{resume}\n\nJob Description:\n{jd}",
        ),
    ]
)


class MatchAnalyzerTool:
    def __init__(self, llm: BaseChatModel, document_store: DocumentStore) -> None:
        self._llm = llm
        self._store = document_store

    def analyze(
        self,
        user_id: str = "default",
        resume: ResumeData | None = None,
        jd: JobDescriptionData | None = None,
    ) -> MatchAnalysis:
        resume = resume or self._store.get_resume(user_id)
        jd = jd or self._store.get_job_description(user_id)
        if not resume or not jd:
            raise ValueError("Upload or analyze both resume and job description first.")
        messages = MATCH_PROMPT.format_messages(
            resume=resume.model_dump_json(),
            jd=jd.model_dump_json(),
        )
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        result = MatchAnalysis.model_validate(parse_llm_json(raw))
        logger.info("tool match_analyzer user=%s score=%s", user_id, result.match_score)
        return result
