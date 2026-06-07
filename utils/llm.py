"""LLM and embedding factories."""

from __future__ import annotations

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from config.settings import Settings, get_settings


def get_chat_model(settings: Settings | None = None) -> ChatGoogleGenerativeAI:
    cfg = settings or get_settings()
    if not cfg.api_key_set:
        raise ValueError("GOOGLE_API_KEY is not set. Add it to your .env file.")
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.google_api_key,
        temperature=0.3,
    )


def get_embeddings(settings: Settings | None = None) -> GoogleGenerativeAIEmbeddings:
    """Gemini embeddings for Chroma RAG (text documents)."""
    cfg = settings or get_settings()
    if not cfg.api_key_set:
        raise ValueError("GOOGLE_API_KEY is not set. Add it to your .env file.")
    return GoogleGenerativeAIEmbeddings(
        model=cfg.gemini_embedding_model,
        google_api_key=cfg.google_api_key,
        task_type="RETRIEVAL_DOCUMENT",
    )
