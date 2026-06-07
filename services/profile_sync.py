"""Sync CareerProfile from parsed resume and job description."""

from __future__ import annotations

import logging

from memory.conversation_memory import CareerProfileMemory
from models.schemas import JobDescriptionData, ResumeData

logger = logging.getLogger(__name__)


def _collect_technologies(resume: ResumeData) -> list[str]:
    tech: list[str] = list(resume.skills)
    for project in resume.projects:
        tech.extend(project.technologies)
    for exp in resume.experience:
        for highlight in exp.highlights:
            if len(highlight) < 80:
                tech.append(highlight)
    return tech


def _infer_roles(resume: ResumeData) -> list[str]:
    roles = [exp.title for exp in resume.experience if exp.title.strip()]
    if resume.summary and len(resume.summary) < 120:
        roles.append(resume.summary.split(".")[0].strip())
    return roles[:8]


def sync_profile_from_resume(
    user_id: str,
    resume: ResumeData,
    *,
    memory_dir=None,
) -> None:
    """Populate career profile fields from structured resume data."""
    from pathlib import Path

    from config.settings import get_settings

    persist = memory_dir or get_settings().memory_dir
    mem = CareerProfileMemory(user_id, persist_dir=Path(persist))

    technologies = _collect_technologies(resume)
    locations: list[str] = []
    if resume.location:
        locations.append(resume.location)
    for exp in resume.experience:
        if exp.location and exp.location not in locations:
            locations.append(exp.location)

    latest_role = resume.experience[0].title if resume.experience else ""
    summary_parts = []
    if resume.summary:
        summary_parts.append(resume.summary)
    elif latest_role:
        summary_parts.append(f"Experienced professional — most recent role: {latest_role}.")
    if resume.years_of_experience:
        summary_parts.append(f"~{resume.years_of_experience} years experience.")

    mem.update(
        skills=resume.skills,
        technologies=technologies[:50],
        preferred_locations=locations,
        preferred_roles=_infer_roles(resume),
        resume_summary=" ".join(summary_parts)[:2000],
        full_name=resume.full_name,
        email=resume.email,
        phone=resume.phone,
        latest_role=latest_role,
        years_of_experience=resume.years_of_experience,
        certifications=resume.certifications,
        education_summary=_education_line(resume),
    )
    logger.info("profile synced from resume user=%s skills=%s", user_id, len(resume.skills))


def _education_line(resume: ResumeData) -> str:
    if not resume.education:
        return ""
    ed = resume.education[0]
    parts = [ed.degree, ed.institution, ed.field_of_study]
    return " — ".join(p for p in parts if p)


def sync_profile_from_jd(
    user_id: str,
    jd: JobDescriptionData,
    *,
    memory_dir=None,
) -> None:
    """Merge job-description context into career profile."""
    from pathlib import Path

    from config.settings import get_settings

    persist = memory_dir or get_settings().memory_dir
    mem = CareerProfileMemory(user_id, persist_dir=Path(persist))

    roles = [jd.title] if jd.title else []
    technologies = list(jd.required_skills) + list(jd.preferred_skills)
    locations = [jd.location] if jd.location else []

    goal = ""
    if jd.title and jd.company:
        goal = f"Target opportunity: {jd.title} at {jd.company}"

    mem.update(
        preferred_roles=roles,
        technologies=technologies,
        preferred_locations=locations,
        career_goals=[goal] if goal else None,
        target_company=jd.company,
        target_role=jd.title,
    )
    logger.info("profile synced from JD user=%s role=%s", user_id, jd.title)
