"""Prompts for resume parsing and structured extraction."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from models.schemas import ResumeData

RESUME_EXTRACTION_SYSTEM = """You are an expert resume parser for a career copilot.

Extract structured information from the resume text provided. Rules:
- Use only information explicitly present in the resume; do not invent employers, dates, or skills.
- Normalize skill names (e.g., "JS" → "JavaScript") but keep original wording when unclear.
- Split compound bullets into separate highlight strings where appropriate.
- Estimate years_of_experience from role dates when possible; omit if unclear.
- Include certifications, licenses, and relevant coursework under certifications when listed.
- Preserve a concise professional summary from the resume's summary/objective section if present.
- Return valid JSON matching the schema below with no markdown fences or commentary.
"""

RESUME_JSON_SCHEMA_HINT = """Expected JSON shape (all keys required; use empty strings/lists/null when unknown):
{{
  "full_name": string | null,
  "email": string | null,
  "phone": string | null,
  "location": string | null,
  "summary": string,
  "skills": string[],
  "experience": [
    {{
      "title": string,
      "company": string,
      "location": string | null,
      "start_date": string | null,
      "end_date": string | null,
      "description": string,
      "highlights": string[]
    }}
  ],
  "education": [
    {{
      "degree": string,
      "institution": string,
      "field_of_study": string | null,
      "graduation_year": string | null,
      "gpa": string | null
    }}
  ],
  "projects": [
    {{
      "name": string,
      "description": string,
      "technologies": string[],
      "url": string | null
    }}
  ],
  "certifications": string[],
  "years_of_experience": number | null
}}
"""

RESUME_HUMAN_TEMPLATE = """Source file: {filename}

Resume text:
---
{resume_text}
---

Parse this resume and respond with JSON only."""

RESUME_EXTRACTION_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", RESUME_EXTRACTION_SYSTEM + "\n\n" + RESUME_JSON_SCHEMA_HINT),
        ("human", RESUME_HUMAN_TEMPLATE),
    ]
)


def get_resume_extraction_prompt() -> ChatPromptTemplate:
    """LangChain prompt for resume → ResumeData extraction."""
    return RESUME_EXTRACTION_PROMPT


def build_resume_messages(
    resume_text: str,
    filename: str = "resume.txt",
) -> list[tuple[str, str]]:
    """Format prompt messages for direct LLM invocation."""
    return RESUME_EXTRACTION_PROMPT.format_messages(
        resume_text=resume_text.strip(),
        filename=filename or "resume.txt",
    )


def parse_resume_response(raw: str) -> ResumeData:
    """Parse LLM JSON string into ResumeData; attaches raw_text when provided."""
    import json

    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    data = json.loads(text)
    return ResumeData.model_validate(data)
