"""Career knowledge base: chunk, embed, store in ChromaDB, and retrieve."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config.settings import Settings, get_settings
from utils.documents import extract_text_from_file
from utils.llm import get_embeddings

logger = logging.getLogger(__name__)

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120


class CareerRetriever:
    """RAG retriever over user career documents (resume, JD, notes)."""

    def __init__(self, user_id: str = "default", settings: Settings | None = None) -> None:
        self.user_id = user_id
        self.settings = settings or get_settings()
        self._embeddings = get_embeddings(self.settings)
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )
        self._vectorstore = self._load_vectorstore()

    def _collection_name(self) -> str:
        safe = self.user_id.replace(" ", "_")
        return f"career_{safe}"

    def _load_vectorstore(self) -> Chroma:
        persist = self.settings.chroma_persist_dir
        persist.mkdir(parents=True, exist_ok=True)
        return Chroma(
            collection_name=self._collection_name(),
            embedding_function=self._embeddings,
            persist_directory=str(persist),
        )

    def add_text(
        self,
        text: str,
        *,
        doc_type: str,
        source: str,
        metadata: dict | None = None,
    ) -> str:
        """Chunk and index plain text; returns document id."""
        doc_id = str(uuid.uuid4())
        meta = {
            "user_id": self.user_id,
            "doc_type": doc_type,
            "source": source,
            "doc_id": doc_id,
            **(metadata or {}),
        }
        docs = self._splitter.create_documents([text], metadatas=[meta])
        self._vectorstore.add_documents(docs, ids=[f"{doc_id}_{i}" for i in range(len(docs))])
        logger.info(
            "retrieval indexed user=%s type=%s chunks=%s",
            self.user_id,
            doc_type,
            len(docs),
        )
        return doc_id

    def add_file(self, path: Path, *, doc_type: str) -> str:
        """Index a PDF via PyPDFLoader or other formats via text extraction."""
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            loader = PyPDFLoader(str(path))
            pages = loader.load()
            for page in pages:
                page.metadata.update(
                    {"user_id": self.user_id, "doc_type": doc_type, "source": path.name}
                )
            chunks = self._splitter.split_documents(pages)
            doc_id = str(uuid.uuid4())
            self._vectorstore.add_documents(
                chunks,
                ids=[f"{doc_id}_{i}" for i in range(len(chunks))],
            )
            logger.info("retrieval indexed pdf user=%s chunks=%s", self.user_id, len(chunks))
            return doc_id
        text = extract_text_from_file(path)
        return self.add_text(text, doc_type=doc_type, source=path.name)

    def retrieve(self, query: str, k: int = 5) -> list[Document]:
        logger.info("retrieval search user=%s query_len=%s k=%s", self.user_id, len(query), k)
        return self._vectorstore.similarity_search(query, k=k)

    def retrieve_formatted(self, query: str, k: int = 5) -> str:
        docs = self.retrieve(query, k=k)
        if not docs:
            return ""
        parts = []
        for i, doc in enumerate(docs, 1):
            src = doc.metadata.get("source", "unknown")
            dtype = doc.metadata.get("doc_type", "note")
            parts.append(f"[{i}] ({dtype}/{src})\n{doc.page_content}")
        return "\n\n".join(parts)
