"""RAG module facade over CareerRetriever."""

from __future__ import annotations

from retrievers.career_retriever import CareerRetriever


def get_retriever(user_id: str = "default") -> CareerRetriever:
    return CareerRetriever(user_id=user_id)


def index_text(user_id: str, text: str, doc_type: str, source: str) -> str:
    return get_retriever(user_id).add_text(text, doc_type=doc_type, source=source)


def search(user_id: str, query: str, k: int = 5) -> str:
    return get_retriever(user_id).retrieve_formatted(query, k=k)
