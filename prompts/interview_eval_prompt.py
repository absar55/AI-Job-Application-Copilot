"""Prompts for evaluating mock interview answers."""

from __future__ import annotations

import json

from langchain_core.prompts import ChatPromptTemplate

from models.schemas import InterviewEvaluation, InterviewQuestion

EVAL_SYSTEM = """You are a senior technical interviewer evaluating a candidate's spoken answer.

Score each dimension 0–100:
- technical_accuracy: factual correctness and depth
- communication: clarity, structure, confidence
- completeness: covers the question without major gaps
- relevance: stays on topic for the role and question

Provide constructive, specific feedback. follow_up_questions should probe weak spots (1–3).
Return valid JSON only — no markdown fences."""

EVAL_SCHEMA = """{{
  "overall_score": number,
  "technical_accuracy": number,
  "communication": number,
  "completeness": number,
  "relevance": number,
  "strengths": string[],
  "weaknesses": string[],
  "improvements": string[],
  "follow_up_questions": string[],
  "summary": string
}}"""

EVAL_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", EVAL_SYSTEM + "\n\nSchema:\n" + EVAL_SCHEMA),
        (
            "human",
            """Role: {role}
Company: {company}
Question category: {category}
Difficulty: {difficulty}

Question:
{question}

Candidate answer:
{answer}

Resume context (brief):
{resume_summary}

Job description context (brief):
{jd_summary}""",
        ),
    ]
)


def build_eval_messages(
    *,
    role: str,
    company: str,
    question: InterviewQuestion,
    answer: str,
    resume_summary: str = "",
    jd_summary: str = "",
) -> list:
    return EVAL_PROMPT.format_messages(
        role=role,
        company=company,
        category=question.category,
        difficulty=question.difficulty,
        question=question.question,
        answer=answer.strip(),
        resume_summary=resume_summary[:1500] or "N/A",
        jd_summary=jd_summary[:1500] or "N/A",
    )


def parse_eval_response(raw: str) -> InterviewEvaluation:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    data = json.loads(text)
    return InterviewEvaluation.model_validate(data)
