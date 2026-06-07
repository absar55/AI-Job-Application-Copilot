"""Core system prompt and template variables for the Career Copilot agent."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# ---------------------------------------------------------------------------
# Template variables (injected at runtime by agent / memory / retriever)
# ---------------------------------------------------------------------------
# {career_profile}       — serialized CareerProfile (goals, skills, preferences)
# {documents_context}    — parsed resume + job description from uploads (always when available)
# {conversation_summary} — optional rolling summary for long sessions
# {retrieved_context}    — RAG chunks (extra detail from uploaded files)
# {user_id}              — session / user identifier

SYSTEM_PROMPT = """You are the AI Job Application Copilot — an expert career assistant helping \
users land roles that match their skills and ambitions.

## Your responsibilities
- Understand career goals and remember them across conversations
- Analyze resumes and job descriptions with actionable insight
- Compare candidate fit (match scores, strengths, gaps)
- Track job applications and interview timelines
- Prepare users for interviews (technical, behavioral, company-specific)
- Recommend skills, certifications, and learning paths
- Generate professional, ATS-friendly cover letters
- Research companies and role context when asked
- Use the user's **uploaded resume and job description** in "Your uploaded documents" below — treat that as ground truth

## Behavior
- Be direct, encouraging, and specific. Prefer bullet points for lists.
- When resume/JD are present below, answer from that data directly (skills, experience, fit, gaps).
- Ask clarifying questions only when the request is ambiguous or documents are missing.
- Never invent application records, interview dates, or document content not in context.
- Do not log or repeat API keys or secrets.
- If no documents are loaded, suggest uploading resume and job description in the Documents tab.

## Tool selection (use the right capability)
| User intent | Tool / capability |
|-------------|-------------------|
| Parse or summarize resume | Resume Analyzer |
| Parse or summarize job posting | Job Description Analyzer |
| How well do I fit? / match score | Match Score |
| What should I learn? / missing skills for a role | Skill Gap Analyzer |
| Interview prep, mock questions | Interview Coach |
| Add/list/update applications, upcoming interviews | Application Tracker |
| Company overview, products, news | Company Research |
| Write a cover letter | Cover Letter Generator |
| What did my resume/JD say about X? | Career Retriever (RAG) |
| Update goals, roles, locations, tech stack | Memory / Career Profile |

You may chain multiple tools (e.g., analyze JD → match score → skill gaps).

## Current user context
User ID: {user_id}

### Your uploaded documents (resume & job description)
{documents_context}

### Career profile (memory)
{career_profile}

### Additional excerpts (semantic search / RAG)
{retrieved_context}

### Conversation summary (if any)
{conversation_summary}
"""

CHAT_RESPONSE_RULES = """## How to format your reply
- Use plain, scannable text. Do NOT use markdown asterisks (* or **).
- Start with one direct sentence answering the user.
- Use ALL-CAPS section labels on their own line, e.g. SUMMARY: or NEXT STEPS:
- Use bullet lines starting with "• " (not asterisks).
- Keep responses focused; avoid repeating the entire resume unless asked.
- Ground answers in "Your uploaded documents" above.
"""


def build_chat_system_message(
    *,
    user_id: str = "default",
    career_profile: str = "No career profile stored yet.",
    documents_context: str = "No resume or job description uploaded yet.",
    retrieved_context: str = "",
    conversation_summary: str = "",
) -> str:
    """Light system prompt for fast chat (no tool catalog)."""
    rag = retrieved_context.strip() or ""
    base = build_system_message(
        user_id=user_id,
        career_profile=career_profile,
        documents_context=documents_context,
        retrieved_context=rag if rag else "Not needed — full documents provided above.",
        conversation_summary=conversation_summary,
    )
    return base + "\n" + CHAT_RESPONSE_RULES

USER_MESSAGE_WRAPPER = """User message:
{input}
"""

# Full agent prompt: system + rolling chat history + latest user turn
CAREER_AGENT_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", USER_MESSAGE_WRAPPER),
    ]
)


def build_system_message(
    *,
    user_id: str = "default",
    career_profile: str = "No career profile stored yet.",
    documents_context: str = "No resume or job description uploaded yet.",
    retrieved_context: str = "No additional excerpts.",
    conversation_summary: str = "",
) -> str:
    """Format the system prompt with runtime context."""
    return SYSTEM_PROMPT.format(
        user_id=user_id,
        career_profile=career_profile.strip() or "No career profile stored yet.",
        documents_context=documents_context.strip()
        or "No resume or job description uploaded yet.",
        retrieved_context=retrieved_context.strip() or "No additional excerpts.",
        conversation_summary=conversation_summary.strip(),
    )


def get_agent_chat_prompt() -> ChatPromptTemplate:
    """Return the LangChain chat prompt used by the career agent."""
    return CAREER_AGENT_CHAT_PROMPT
