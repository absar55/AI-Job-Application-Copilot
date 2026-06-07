"""Prompts for ATS-friendly, personalized cover letter generation."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from models.schemas import CoverLetter

COVER_LETTER_SYSTEM = """You are an expert career writer creating tailored, professional cover letters.

Requirements:
- Tone: confident, professional, human — avoid clichés ("thrilled to apply", "perfect fit").
- Length: 3–4 body paragraphs, roughly 250–400 words total.
- ATS-friendly: naturally include role-relevant keywords from the job description without keyword stuffing.
- Personalization: reference the company and role specifically; tie candidate experience to JD requirements.
- Truthfulness: only claim skills and achievements supported by the resume summary provided.
- Structure: strong opening (why this role/company), evidence paragraphs (impact + alignment), closing with call to action.
- Do not include placeholders like [Your Name]; use candidate_name when provided, otherwise omit sign-off name.
- Return valid JSON matching the schema below with no markdown fences or commentary.
- full_text must be the complete letter (salutation through sign-off) as a single string with paragraph breaks.
"""

COVER_LETTER_JSON_SCHEMA_HINT = """Expected JSON shape (all keys required):
{{
  "company": string,
  "role": string,
  "salutation": string,
  "body_paragraphs": string[],
  "closing": string,
  "full_text": string,
  "ats_keywords": string[]
}}

body_paragraphs should contain 3–4 strings (one per paragraph). ats_keywords lists JD terms woven into the letter.
"""

COVER_LETTER_HUMAN_TEMPLATE = """Company: {company}
Role: {role}
Candidate name: {candidate_name}

Resume summary:
{resume_summary}

Job description:
{jd_text}

Company context (research notes if any):
{company_context}

User instructions (tone, highlights to emphasize):
{user_instructions}

Write a personalized cover letter for this application."""

COVER_LETTER_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", COVER_LETTER_SYSTEM + "\n\n" + COVER_LETTER_JSON_SCHEMA_HINT),
        ("human", COVER_LETTER_HUMAN_TEMPLATE),
    ]
)


def get_cover_letter_prompt() -> ChatPromptTemplate:
    """LangChain prompt for cover letter → CoverLetter."""
    return COVER_LETTER_PROMPT


def build_cover_letter_messages(
    *,
    company: str,
    role: str,
    resume_summary: str,
    jd_text: str,
    candidate_name: str = "",
    company_context: str = "Not provided.",
    user_instructions: str = "",
) -> list:
    """Format prompt messages for direct LLM invocation."""
    return COVER_LETTER_PROMPT.format_messages(
        company=company.strip() or "the company",
        role=role.strip() or "the position",
        candidate_name=candidate_name.strip(),
        resume_summary=resume_summary.strip() or "Not provided.",
        jd_text=jd_text.strip() or "Not provided.",
        company_context=company_context.strip() or "Not provided.",
        user_instructions=user_instructions.strip(),
    )


def parse_cover_letter_response(raw: str) -> CoverLetter:
    """Parse LLM JSON string into CoverLetter."""
    import json

    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    data = json.loads(text)
    letter = CoverLetter.model_validate(data)
    if not letter.full_text and letter.body_paragraphs:
        parts = [letter.salutation, *letter.body_paragraphs, letter.closing]
        letter = letter.model_copy(
            update={"full_text": "\n\n".join(p for p in parts if p)},
        )
    return letter
