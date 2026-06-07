"""Cover letter generator tool."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel

from models.schemas import CoverLetter, CompanyResearch
from prompts.cover_letter_prompt import build_cover_letter_messages, parse_cover_letter_response
from services.document_store import DocumentStore

logger = logging.getLogger(__name__)


class CoverLetterGeneratorTool:
    def __init__(self, llm: BaseChatModel, document_store: DocumentStore) -> None:
        self._llm = llm
        self._store = document_store

    def generate(
        self,
        company: str = "",
        role: str = "",
        user_id: str = "default",
        candidate_name: str = "",
        company_context: str = "",
        user_instructions: str = "",
        company_research: CompanyResearch | None = None,
    ) -> CoverLetter:
        if not company or not role:
            resolved_company, resolved_role = self._store.require_job_context(user_id)
            company = company or resolved_company
            role = role or resolved_role
        resume_summary = self._store.get_resume_summary(user_id)
        jd_text = self._store.get_raw_jd(user_id)
        if company_research:
            company_context = (
                f"{company_research.overview}\nProducts: {', '.join(company_research.products)}"
            )
        messages = build_cover_letter_messages(
            company=company,
            role=role,
            resume_summary=resume_summary,
            jd_text=jd_text,
            candidate_name=candidate_name,
            company_context=company_context,
            user_instructions=user_instructions,
        )
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        result = parse_cover_letter_response(raw)
        logger.info("tool cover_letter_generator company=%s role=%s", company, role)
        return result
