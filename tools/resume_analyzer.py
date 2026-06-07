"""Resume analyzer tool: PDF/DOCX/text → structured ResumeData."""

from __future__ import annotations

import logging
from pathlib import Path

from langchain_core.language_models import BaseChatModel

from models.schemas import ResumeData
from prompts.resume_prompt import build_resume_messages, parse_resume_response
from retrievers.career_retriever import CareerRetriever
from services.document_store import DocumentStore
from utils.documents import extract_text_from_file

logger = logging.getLogger(__name__)


class ResumeAnalyzerTool:
    def __init__(
        self,
        llm: BaseChatModel,
        document_store: DocumentStore,
        retriever: CareerRetriever | None = None,
    ) -> None:
        self._llm = llm
        self._store = document_store
        self._retriever = retriever

    def analyze_text(self, resume_text: str, user_id: str = "default", filename: str = "resume.txt") -> ResumeData:
        messages = build_resume_messages(resume_text, filename=filename)
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        data = parse_resume_response(raw)
        data = data.model_copy(update={"raw_text": resume_text})
        self._store.set_resume(user_id, data, raw_text=resume_text)
        if self._retriever:
            try:
                self._retriever.add_text(resume_text, doc_type="resume", source=filename)
            except Exception as exc:
                logger.warning("RAG indexing skipped for resume: %s", exc)
        logger.info("tool resume_analyzer user=%s skills=%s", user_id, len(data.skills))
        return data

    def analyze_file(self, path: Path, user_id: str = "default") -> ResumeData:
        text = extract_text_from_file(path)
        return self.analyze_text(text, user_id=user_id, filename=path.name)
