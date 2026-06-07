"""Mock interview session flow: question → answer → evaluation → next."""

from __future__ import annotations

import json
import logging

from langchain_core.language_models import BaseChatModel

from db.repositories import InterviewRepository
from memory.conversation_memory import CareerProfileMemory
from models.schemas import (
    InterviewEvaluation,
    InterviewPrep,
    InterviewQuestion,
    MockInterviewSession,
)
from tools.interview_coach import InterviewCoachTool
from tools.interview_evaluator import InterviewEvaluatorTool
from services.document_store import DocumentStore

logger = logging.getLogger(__name__)


def flatten_questions(prep: InterviewPrep) -> list[InterviewQuestion]:
    """Order: JD technical (~85%), resume technical (~15%), behavioral interleaved."""
    jd_qs = [q for q in prep.technical_questions if "resume" not in q.category.lower()]
    resume_qs = [q for q in prep.technical_questions if "resume" in q.category.lower()]
    if not jd_qs and not resume_qs:
        jd_qs = list(prep.technical_questions)

    behavioral = list(prep.behavioral_questions)
    company = list(prep.company_questions)

    total = max(len(jd_qs) + len(resume_qs) + len(behavioral), 8)
    jd_target = max(1, round(total * 0.85))
    resume_target = max(1, round(total * 0.15))

    ordered: list[InterviewQuestion] = []
    bi = 0
    for i in range(jd_target):
        if i < len(jd_qs):
            ordered.append(jd_qs[i])
        if behavioral and i % 2 == 1 and bi < len(behavioral):
            ordered.append(behavioral[bi])
            bi += 1
    for i in range(resume_target):
        if i < len(resume_qs):
            ordered.append(resume_qs[i])
    while bi < len(behavioral):
        ordered.append(behavioral[bi])
        bi += 1
    for cq in company[:2]:
        ordered.append(cq)
    return ordered or (jd_qs + resume_qs + behavioral)


class MockInterviewService:
    def __init__(
        self,
        llm: BaseChatModel,
        document_store: DocumentStore,
    ) -> None:
        self._llm = llm
        self._store = document_store
        self._coach = InterviewCoachTool(llm, document_store)
        self._evaluator = InterviewEvaluatorTool(llm, document_store)
        self._repo = InterviewRepository()

    def start(
        self,
        user_id: str = "default",
        role: str = "",
        company: str = "",
        context: str = "",
    ) -> MockInterviewSession:
        prep = self._coach.prepare(role, company, user_id=user_id, user_context=context)
        questions = flatten_questions(prep)
        if not questions:
            raise ValueError("No interview questions generated. Upload resume and JD first.")
        prep.technical_questions = questions
        session_id = self._repo.create_session(
            user_id, prep.role, prep.company, prep
        )
        first = questions[0]
        self._repo.save_turn(
            session_id,
            user_id,
            0,
            first.model_dump(),
        )
        career = CareerProfileMemory(user_id)
        career.update(interview_history_count=career.profile.interview_history_count + 1)
        logger.info("mock interview started user=%s session=%s", user_id, session_id)
        return MockInterviewSession(
            id=session_id,
            user_id=user_id,
            role=prep.role,
            company=prep.company,
            status="active",
            current_index=0,
            total_questions=len(questions),
            current_question=first,
        )

    def _load_questions(self, row: dict) -> list[InterviewQuestion]:
        prep = InterviewPrep.model_validate(json.loads(row["questions_json"]))
        flat = flatten_questions(prep)
        return flat or prep.technical_questions + prep.behavioral_questions

    def submit_answer(
        self,
        session_id: str,
        user_id: str,
        answer: str,
    ) -> dict:
        row = self._repo.get_session(session_id, user_id)
        if not row:
            raise ValueError("Interview session not found.")
        if row["status"] == "completed":
            raise ValueError("Interview session already completed.")

        questions = self._load_questions(row)
        idx = int(row["current_index"])
        if idx >= len(questions):
            raise ValueError("No more questions in this session.")

        question = questions[idx]
        evaluation = self._evaluator.evaluate(
            role=row["role"],
            company=row["company"] or "",
            question=question,
            answer=answer,
            user_id=user_id,
        )
        self._repo.update_turn_answer(
            session_id,
            idx,
            answer,
            evaluation.model_dump(),
        )

        next_idx = idx + 1
        next_question: InterviewQuestion | None = None
        status = "active"
        if next_idx >= len(questions):
            status = "completed"
            self._repo.update_index(session_id, next_idx, status)
        else:
            self._repo.update_index(session_id, next_idx, status)
            next_question = questions[next_idx]
            self._repo.save_turn(
                session_id,
                user_id,
                next_idx,
                next_question.model_dump(),
            )

        return {
            "session_id": session_id,
            "status": status,
            "question_index": idx,
            "evaluation": evaluation,
            "next_question": next_question,
            "total_questions": len(questions),
            "progress": min(next_idx, len(questions)),
        }

    def list_sessions(self, user_id: str) -> list[dict]:
        return self._repo.list_sessions(user_id)

    def get_session_detail(self, session_id: str, user_id: str) -> dict:
        row = self._repo.get_session(session_id, user_id)
        if not row:
            raise ValueError("Session not found.")
        turns = self._repo.get_turns(session_id, user_id)
        return {
            "session": dict(row),
            "turns": [
                {
                    "turn_index": t["turn_index"],
                    "question": json.loads(t["question_json"]),
                    "user_answer": t["user_answer"],
                    "evaluation": json.loads(t["evaluation_json"])
                    if t.get("evaluation_json")
                    else None,
                }
                for t in turns
            ],
        }
