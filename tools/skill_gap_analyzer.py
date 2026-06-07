"""Skill gap analyzer tool."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from memory.conversation_memory import CareerProfileMemory
from models.schemas import SkillGapAnalysis, SkillGapItem
from services.document_store import DocumentStore
from utils.json_parse import parse_llm_json

logger = logging.getLogger(__name__)

SKILL_GAP_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Analyze skill gaps for the target role. Return JSON only with keys: "
            "target_role, current_skills, gaps, technologies_to_learn, certifications, "
            "learning_roadmap, summary. "
            "Each gap must be an object with skill, priority (high|medium|low), reason, resources (array). "
            "No markdown fences.",
        ),
        (
            "human",
            "Target role: {target_role}\nCareer profile:\n{profile}\nResume:\n{resume}\nJD:\n{jd}",
        ),
    ]
)


def _normalize_gaps(raw_gaps: list) -> list[dict]:
    normalized: list[dict] = []
    for item in raw_gaps or []:
        if isinstance(item, str):
            normalized.append(
                {"skill": item, "priority": "medium", "reason": "", "resources": []}
            )
        elif isinstance(item, dict):
            p = str(item.get("priority", "medium")).lower()
            if "high" in p:
                priority = "high"
            elif "low" in p:
                priority = "low"
            else:
                priority = "medium"
            normalized.append(
                {
                    "skill": item.get("skill", "Unknown"),
                    "priority": priority,
                    "reason": item.get("reason", ""),
                    "resources": item.get("resources") or [],
                }
            )
    return normalized


class SkillGapAnalyzerTool:
    def __init__(
        self,
        llm: BaseChatModel,
        document_store: DocumentStore,
        career_memory: CareerProfileMemory | None = None,
    ) -> None:
        self._llm = llm
        self._store = document_store
        self._career_memory = career_memory

    def analyze(
        self,
        user_id: str = "default",
        target_role: str = "",
        job_description: str | None = None,
    ) -> SkillGapAnalysis:
        resume = self._store.get_resume(user_id)
        jd = self._store.get_job_description(user_id)
        if not resume and not jd and not job_description:
            raise ValueError(
                "Upload your resume and/or job description first (Documents tab)."
            )

        profile = ""
        if self._career_memory:
            profile = self._career_memory.format_for_prompt()

        role_label = target_role or (jd.title if jd else "") or (jd.company if jd else "") or "Target role"

        messages = SKILL_GAP_PROMPT.format_messages(
            target_role=role_label,
            profile=profile or "None",
            resume=resume.model_dump_json() if resume else "None",
            jd=job_description or (jd.model_dump_json() if jd else "None"),
        )
        response = self._llm.invoke(messages)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        data = parse_llm_json(raw)
        if "gaps" in data:
            data["gaps"] = _normalize_gaps(data.get("gaps", []))
        if not data.get("target_role"):
            data["target_role"] = role_label
        result = SkillGapAnalysis.model_validate(data)
        logger.info("tool skill_gap_analyzer user=%s gaps=%s", user_id, len(result.gaps))
        return result
