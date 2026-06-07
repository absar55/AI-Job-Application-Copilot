"""Per-user resume and JD store backed by SQLite."""

from __future__ import annotations

from db.repositories import JobDescriptionRepository, ResumeRepository
from models.schemas import JobDescriptionData, ResumeData


class DocumentStore:
    def __init__(self) -> None:
        self._resumes = ResumeRepository()
        self._jds = JobDescriptionRepository()

    def set_resume(self, user_id: str, data: ResumeData, raw_text: str | None = None) -> None:
        self._resumes.save(user_id, data, raw_text)

    def get_resume(self, user_id: str) -> ResumeData | None:
        data, _ = self._resumes.get(user_id)
        return data

    def set_job_description(
        self, user_id: str, data: JobDescriptionData, raw_text: str | None = None
    ) -> None:
        self._jds.save(user_id, data, raw_text)

    def get_job_description(self, user_id: str) -> JobDescriptionData | None:
        data, _ = self._jds.get(user_id)
        return data

    def get_raw_jd(self, user_id: str) -> str:
        jd, raw = self._jds.get(user_id)
        return raw or (jd.raw_text if jd else "") or ""

    def get_resume_summary(self, user_id: str) -> str:
        resume = self.get_resume(user_id)
        if not resume:
            return ""
        if resume.summary:
            return resume.summary
        skills = ", ".join(resume.skills[:15])
        return f"Skills: {skills}" if skills else resume.model_dump_json()[:1500]

    def get_job_context(self, user_id: str) -> dict:
        jd = self.get_job_description(user_id)
        resume = self.get_resume(user_id)
        if not jd:
            return {
                "has_jd": False,
                "has_resume": resume is not None,
                "company": "",
                "role": "",
                "title": "",
                "location": "",
            }
        return {
            "has_jd": True,
            "has_resume": resume is not None,
            "company": jd.company or "",
            "role": jd.title or "",
            "title": jd.title or "",
            "location": jd.location or "",
        }

    def require_job_context(self, user_id: str) -> tuple[str, str]:
        ctx = self.get_job_context(user_id)
        if not ctx["has_jd"]:
            raise ValueError("Upload a job description first (Documents tab).")
        return ctx["company"] or "the company", ctx["role"] or "the position"

    def format_for_chat_context(self, user_id: str, *, max_chars: int = 6000) -> str:
        sections: list[str] = []
        resume = self.get_resume(user_id)
        if resume:
            exp_lines = [
                f"- {e.title} at {e.company} ({e.start_date or '?'} – {e.end_date or 'present'})"
                for e in resume.experience[:6]
            ]
            sections.append(
                "\n".join(
                    [
                        f"### Uploaded resume [user: {user_id}]",
                        f"Name: {resume.full_name or 'N/A'}",
                        f"Summary: {resume.summary or 'N/A'}",
                        f"Skills: {', '.join(resume.skills) or 'N/A'}",
                        "Experience:\n" + ("\n".join(exp_lines) if exp_lines else "N/A"),
                        f"Education: {', '.join(f'{ed.degree} @ {ed.institution}' for ed in resume.education[:4]) or 'N/A'}",
                        f"Certifications: {', '.join(resume.certifications) or 'N/A'}",
                    ]
                )
            )
        jd = self.get_job_description(user_id)
        if jd:
            sections.append(
                "\n".join(
                    [
                        f"### Uploaded job description [user: {user_id}]",
                        f"Role: {jd.title or 'N/A'}",
                        f"Company: {jd.company or 'N/A'}",
                        f"Required skills: {', '.join(jd.required_skills) or 'N/A'}",
                        f"Responsibilities:\n"
                        + ("\n".join(f"- {r}" for r in jd.responsibilities[:12]) or "N/A"),
                    ]
                )
            )
        if not sections:
            return f"No documents loaded for user_id={user_id}. Upload resume and JD in Documents."
        text = "\n\n".join(sections)
        return text[: max_chars - 20] + "\n… [truncated]" if len(text) > max_chars else text


_document_store = DocumentStore()


def get_document_store() -> DocumentStore:
    return _document_store
