"""Agent orchestration prompts: ReAct reasoning, tool catalog, and answer formatting."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from prompts.system_prompt import SYSTEM_PROMPT, build_system_message

# ---------------------------------------------------------------------------
# ReAct / tool-calling orchestration (layered on top of SYSTEM_PROMPT)
# ---------------------------------------------------------------------------

AGENT_ORCHESTRATION = """## Agent orchestration

You are an autonomous career agent with access to tools. For each user message:

1. **Plan** — Identify intent (single or multi-step).
2. **Act** — Call the minimum tools needed with precise inputs.
3. **Observe** — Read tool output; call follow-up tools if required.
4. **Respond** — Synthesize a clear final answer for the user.

### Rules
- Choose tools yourself; do not ask the user which tool to run unless inputs are missing.
- Pass full job description or role text to analyzers when the user pasted it inline.
- After structured tool output (JSON), translate into readable prose; keep scores and lists explicit.
- Update career memory when the user states new goals, target roles, locations, or technologies.
- Logically order chains: e.g. `resume_analyzer` → `jd_analyzer` → `match_analyzer` → `skill_gap_analyzer`.
- For document-specific questions ("What did my resume say about Python?"), use **career_retriever** first.
- For cover letters, ensure resume + JD context exist (retriever or recent analyzer output) before **cover_letter_generator**.

### Final response format
- Start with a one-sentence direct answer.
- Use ALL-CAPS section labels (e.g. SUMMARY:, NEXT STEPS:) — no markdown asterisks.
- Use "• " for bullet lists.
- End with 1–3 concrete next actions when helpful.
- Mention which tools you used only if it aids transparency (optional, brief).
"""

REACT_THOUGHT_FORMAT = """When reasoning internally, use this pattern before each tool call:
Thought: <why this tool now>
Action: <tool_name>
Action Input: <JSON or plain text input>

After tools return, continue until you can give the final answer without another tool.
"""

# Catalog aligned with tools/*.py (descriptions exposed to the agent)
TOOL_CATALOG: dict[str, str] = {
    "resume_analyzer": (
        "Extract skills, experience, education, projects, and certifications from an uploaded "
        "or pasted resume (PDF/DOCX/text). Use when parsing or summarizing a CV."
    ),
    "jd_analyzer": (
        "Extract required/preferred skills, responsibilities, and experience requirements from a "
        "job description. Use when analyzing a job posting."
    ),
    "match_analyzer": (
        "Compare resume vs job description. Returns match score, missing skills, strengths, "
        "weaknesses. Use for 'how well do I fit' or application prioritization."
    ),
    "skill_gap_analyzer": (
        "Recommend missing skills, technologies, certifications, and a learning roadmap toward a "
        "target role. Use for 'what should I learn' or career pivot questions."
    ),
    "interview_coach": (
        "Generate technical, behavioral, and company-specific interview questions with suggested "
        "answers, resources, and weak areas. Use for interview preparation."
    ),
    "application_tracker": (
        "Add, list, filter, or update job applications (company, role, status, dates, notes). "
        "Use for application tracking and upcoming interviews."
    ),
    "company_research": (
        "Summarize company overview, products, industry, news, and role context. "
        "Designed for future search API integration."
    ),
    "cover_letter_generator": (
        "Write a professional, ATS-friendly, personalized cover letter from resume + JD + company info."
    ),
    "career_retriever": (
        "RAG search over uploaded resumes, JDs, and career notes. Use for factual lookups from documents."
    ),
    "update_career_memory": (
        "Persist career goals, preferred roles, locations, technologies, and skills to the user profile."
    ),
}


def format_tool_catalog() -> str:
    """Render tool catalog as markdown for the agent system message."""
    lines = ["### Available tools", ""]
    for name, description in TOOL_CATALOG.items():
        lines.append(f"- **{name}**: {description}")
    return "\n".join(lines)


COMBINED_AGENT_SYSTEM = (
    SYSTEM_PROMPT
    + "\n"
    + AGENT_ORCHESTRATION
    + "\n"
    + format_tool_catalog()
    + "\n"
    + REACT_THOUGHT_FORMAT
)

AGENT_HUMAN_TEMPLATE = """{input}

Remember: select and run tools as needed, then reply to the user."""


def build_agent_system_message(
    *,
    user_id: str = "default",
    career_profile: str = "No career profile stored yet.",
    documents_context: str = "No resume or job description uploaded yet.",
    retrieved_context: str = "No additional excerpts.",
    conversation_summary: str = "",
) -> str:
    """System message for the career agent: persona + context + orchestration + tools."""
    base = build_system_message(
        user_id=user_id,
        career_profile=career_profile,
        documents_context=documents_context,
        retrieved_context=retrieved_context,
        conversation_summary=conversation_summary,
    )
    return (
        base
        + "\n"
        + AGENT_ORCHESTRATION
        + "\n"
        + format_tool_catalog()
        + "\n"
        + REACT_THOUGHT_FORMAT
    )


# LangChain executor prompt: dynamic system (built at runtime) + history + input
CAREER_AGENT_EXECUTOR_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", "{agent_system}"),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", AGENT_HUMAN_TEMPLATE),
    ]
)


def get_executor_prompt() -> ChatPromptTemplate:
    """Prompt template for agent executor with injected `agent_system` message."""
    return CAREER_AGENT_EXECUTOR_PROMPT


def get_tool_description(tool_name: str) -> str:
    """Return catalog description for a single tool (for StructuredTool docstrings)."""
    return TOOL_CATALOG.get(tool_name, "Career copilot tool.")
