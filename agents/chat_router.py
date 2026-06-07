"""Route chat messages to fast direct LLM vs tool-calling agent."""

from __future__ import annotations

TOOL_TRIGGERS: tuple[str, ...] = (
    "match score",
    "how well do i",
    "how well do i fit",
    "fit for this",
    "skill gap",
    "missing skill",
    "what should i learn",
    "cover letter",
    "write a letter",
    "interview prep",
    "prepare me for",
    "mock interview",
    "add application",
    "track application",
    "list applications",
    "applied to",
    "companies have i",
    "company research",
    "research the company",
    "analyze this resume",
    "parse this job",
    "run match",
    "generate letter",
    "upcoming interview",
)

RAG_TRIGGERS: tuple[str, ...] = (
    "what did my resume",
    "what does my resume",
    "in my cv",
    "in my resume",
    "jd say",
    "job description say",
    "uploaded document",
    "my cover letter",
)


def needs_tools(message: str) -> bool:
    """True when the user likely needs agent tools (slow path)."""
    lower = message.lower().strip()
    return any(trigger in lower for trigger in TOOL_TRIGGERS)


def needs_rag(message: str, has_documents: bool) -> bool:
    """Extra RAG search — skip when full docs already in prompt unless specific lookup."""
    if not has_documents:
        return False
    lower = message.lower().strip()
    return any(trigger in lower for trigger in RAG_TRIGGERS)
