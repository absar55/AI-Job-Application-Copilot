"""Application tracker — SQLite per user_id."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from uuid import uuid4

from config.settings import Settings, get_settings
from db.repositories import ApplicationRepository
from models.schemas import ApplicationRecord, ApplicationStats, ApplicationStatus, JobDescriptionData
from services.document_store import DocumentStore

logger = logging.getLogger(__name__)


class ApplicationTrackerTool:
    def __init__(
        self,
        settings: Settings | None = None,
        document_store: DocumentStore | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._store = document_store
        self._repo = ApplicationRepository()

    def _load_all(self, user_id: str) -> list[ApplicationRecord]:
        return self._repo.load_all(user_id)

    def _persist(self, user_id: str, records: list[ApplicationRecord]) -> None:
        self._repo.save_all(user_id, records)

    def add(
        self,
        company: str,
        role: str,
        user_id: str = "default",
        status: ApplicationStatus = ApplicationStatus.APPLIED,
        applied_date: date | None = None,
        interview_date: date | None = None,
        notes: str = "",
        job_url: str | None = None,
        match_score: float | None = None,
        source: str = "manual",
    ) -> ApplicationRecord:
        record = ApplicationRecord(
            id=str(uuid4()),
            user_id=user_id,
            company=company.strip(),
            role=role.strip(),
            status=status,
            applied_date=applied_date or date.today(),
            interview_date=interview_date,
            notes=notes,
            job_url=job_url,
            match_score=match_score,
            source=source,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        self._repo.upsert(record)
        logger.info("application added user=%s company=%s", user_id, company)
        return record

    def add_from_job_description(
        self,
        user_id: str = "default",
        jd: JobDescriptionData | None = None,
        *,
        document_store: DocumentStore | None = None,
        match_score: float | None = None,
        status: ApplicationStatus = ApplicationStatus.APPLIED,
    ) -> ApplicationRecord:
        store = document_store or self._store
        if store is None:
            from services.document_store import get_document_store

            store = get_document_store()
        jd = jd or store.get_job_description(user_id)
        if not jd:
            raise ValueError("Upload a job description first.")
        return self.add(
            company=jd.company or "Unknown",
            role=jd.title or "Unknown",
            user_id=user_id,
            status=status,
            notes=f"Required: {', '.join(jd.required_skills[:12])}",
            match_score=match_score,
            source="job_upload",
        )

    def list_all(self, user_id: str = "default") -> list[ApplicationRecord]:
        return sorted(
            self._load_all(user_id),
            key=lambda r: (r.applied_date or date.min),
            reverse=True,
        )

    def get_stats(self, user_id: str = "default") -> ApplicationStats:
        records = self._load_all(user_id)
        upcoming = len(self.upcoming_interviews(user_id))
        counts = {s: 0 for s in ApplicationStatus}
        for r in records:
            counts[r.status] = counts.get(r.status, 0) + 1
        return ApplicationStats(
            total=len(records),
            applied=counts.get(ApplicationStatus.APPLIED, 0),
            interview_scheduled=counts.get(ApplicationStatus.INTERVIEW_SCHEDULED, 0),
            rejected=counts.get(ApplicationStatus.REJECTED, 0),
            offer_received=counts.get(ApplicationStatus.OFFER_RECEIVED, 0),
            withdrawn=counts.get(ApplicationStatus.WITHDRAWN, 0),
            upcoming_interviews=upcoming,
        )

    def upcoming_interviews(self, user_id: str = "default") -> list[ApplicationRecord]:
        today = date.today()
        return [
            r
            for r in self._load_all(user_id)
            if r.status == ApplicationStatus.INTERVIEW_SCHEDULED
            and r.interview_date
            and r.interview_date >= today
        ]

    def update_record(
        self,
        application_id: str,
        user_id: str = "default",
        *,
        status: ApplicationStatus | None = None,
        interview_date: date | None = None,
        notes: str | None = None,
        match_score: float | None = None,
    ) -> ApplicationRecord:
        records = self._load_all(user_id)
        for r in records:
            if r.id == application_id:
                updates: dict = {"updated_at": datetime.now(UTC)}
                if status is not None:
                    updates["status"] = status
                if interview_date is not None:
                    updates["interview_date"] = interview_date
                if notes is not None:
                    updates["notes"] = notes
                if match_score is not None:
                    updates["match_score"] = match_score
                updated = r.model_copy(update=updates)
                self._repo.upsert(updated)
                return updated
        raise ValueError(f"Application not found: {application_id}")

    def delete(self, application_id: str, user_id: str = "default") -> None:
        self._repo.delete(user_id, application_id)

    def find_duplicate(self, user_id: str, company: str, role: str) -> ApplicationRecord | None:
        cl, rl = company.strip().lower(), role.strip().lower()
        for r in self._load_all(user_id):
            if r.company.lower() == cl and r.role.lower() == rl:
                return r
        return None
