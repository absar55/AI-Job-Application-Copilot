"""Job description analyzer tool."""

from __future__ import annotations

import json
import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from models.schemas import JobDescriptionData
from pathlib import Path

from retrievers.career_retriever import CareerRetriever
from services.document_store import DocumentStore
from utils.documents import extract_text_from_file

logger = logging.getLogger(__name__)

JD_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Extract structured job description fields. Return JSON only matching JobDescriptionData: "
            "title, company, location, employment_type, required_skills[], preferred_skills[], "
            "responsibilities[], experience_requirements, education_requirements, salary_range, keywords[].",
        ),
        ("human", "Job description:\n---\n{jd_text}\n---"),
    ]
)


class JobDescriptionAnalyzerTool:
    def __init__(
        self,
        llm: BaseChatModel,
        document_store: DocumentStore,
        retriever: CareerRetriever | None = None,
    ) -> None:
        self._llm = llm
        self._store = document_store
        self._retriever = retriever

    def analyze_text(self, jd_text: str, user_id: str = "default", source: str = "jd.txt") -> JobDescriptionData:
        messages = JD_PROMPT.format_messages(jd_text=jd_text.strip())
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        text = raw.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        data = JobDescriptionData.model_validate(json.loads(text))
        data = data.model_copy(update={"raw_text": jd_text})
        self._store.set_job_description(user_id, data, raw_text=jd_text)
        if self._retriever:
            try:
                self._retriever.add_text(jd_text, doc_type="job_description", source=source)
            except Exception as exc:
                logger.warning("RAG indexing skipped for JD: %s", exc)
        logger.info("tool jd_analyzer user=%s title=%s", user_id, data.title)
        return data

    def analyze_file(self, path: Path, user_id: str = "default") -> JobDescriptionData:
        text = extract_text_from_file(path)
        return self.analyze_text(text, user_id=user_id, source=path.name)
