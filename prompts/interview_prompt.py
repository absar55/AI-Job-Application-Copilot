"""Prompts for interview preparation and coaching."""

from __future__ import annotations

import json

from langchain_core.prompts import ChatPromptTemplate

from models.schemas import InterviewPrep

INTERVIEW_PREP_SYSTEM = """You are an expert technical interview coach — flagship feature of a career copilot.

QUESTION DISTRIBUTION (strict):
- 80–90% Job Description focused (category: "technical-jd")
  Draw from required skills, responsibilities, technologies, tools, frameworks in the JD.
  Examples: RAG architecture, retriever design, embeddings, chunk overlap, FastAPI patterns.
- 10–20% Resume focused (category: "technical-resume")
  Deep-dive projects, experience, certifications, technologies the candidate actually used.
  Ask follow-ups: why that tech, challenges, metrics, trade-offs.
- Behavioral questions (category: "behavioral") — ALWAYS include at least 5
  Cover: stress, conflict, leadership, communication, decision making, time management,
  problem solving, project failure, prioritization.
- Optional company questions (category: "company") — 2–3 when company is known.

Rules:
- technical_questions array must mix technical-jd and technical-resume using the category field.
- JD questions must reference specific skills/tools from the job description.
- Resume questions must reference specific projects/experience from the resume.
- suggested_answer: concise outline, not a script.
- weak_areas: gaps between resume and JD.
- Return valid JSON only — no markdown fences."""

INTERVIEW_JSON_SCHEMA_HINT = """Expected JSON:
{{
  "role": string,
  "company": string,
  "technical_questions": [
    {{
      "category": "technical-jd | technical-resume",
      "question": string,
      "suggested_answer": string,
      "tips": string[],
      "difficulty": "easy | medium | hard"
    }}
  ],
  "behavioral_questions": [ category behavioral ],
  "company_questions": [ category company ],
  "weak_areas": string[],
  "learning_resources": string[],
  "preparation_notes": string
}}

Targets: 8-12 technical mostly technical-jd, 5+ behavioral, 2-3 company."""

INTERVIEW_HUMAN_TEMPLATE = """Target role: {role}
Company: {company}

Candidate resume (structured):
{resume_summary}

Job description (structured):
{jd_summary}

Career profile:
{career_profile}

Additional context:
{user_context}

Generate interview prep following the 80–90% JD / 10–20% resume / behavioral distribution."""

INTERVIEW_PREP_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", INTERVIEW_PREP_SYSTEM + "\n\n" + INTERVIEW_JSON_SCHEMA_HINT),
        ("human", INTERVIEW_HUMAN_TEMPLATE),
    ]
)


def get_interview_prep_prompt() -> ChatPromptTemplate:
    return INTERVIEW_PREP_PROMPT


def build_interview_messages(
    *,
    role: str,
    company: str = "",
    resume_summary: str = "Not provided.",
    jd_summary: str = "Not provided.",
    career_profile: str = "",
    user_context: str = "",
) -> list:
    return INTERVIEW_PREP_PROMPT.format_messages(
        role=role.strip() or "General role",
        company=company.strip() or "Unknown company",
        resume_summary=resume_summary.strip() or "Not provided.",
        jd_summary=jd_summary.strip() or "Not provided.",
        career_profile=career_profile.strip() or "Not provided.",
        user_context=user_context.strip(),
    )


def parse_interview_response(raw: str) -> InterviewPrep:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    data = json.loads(text)
    return InterviewPrep.model_validate(data)
