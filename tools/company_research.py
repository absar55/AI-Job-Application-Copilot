"""Company research tool (LLM-based; ready for search API integration)."""

from __future__ import annotations

import json
import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from models.schemas import CompanyResearch

logger = logging.getLogger(__name__)

COMPANY_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Research the company for a job seeker. Return JSON for CompanyResearch. "
            "Use general knowledge; set sources_note to 'LLM knowledge — integrate search API for live data'. "
            "Fields: company, overview, products[], industry, recent_news[], role_context, culture_notes.",
        ),
        ("human", "Company: {company}\nRole: {role}\nExtra context: {context}"),
    ]
)


class CompanyResearchTool:
    def __init__(self, llm: BaseChatModel) -> None:
        self._llm = llm

    def research(self, company: str, role: str = "", context: str = "") -> CompanyResearch:
        messages = COMPANY_PROMPT.format_messages(company=company, role=role, context=context)
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        text = raw.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        result = CompanyResearch.model_validate(json.loads(text))
        logger.info("tool company_research company=%s", company)
        return result
