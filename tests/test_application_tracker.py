from datetime import date

from db.repositories import JobDescriptionRepository
from models.schemas import ApplicationStatus, JobDescriptionData
from services.document_store import DocumentStore
from tools.application_tracker import ApplicationTrackerTool


def test_application_tracker_per_user(isolated_settings):
    tracker = ApplicationTrackerTool(isolated_settings)
    record = tracker.add(company="OpenAI", role="AI Engineer", user_id="alice")
    assert record.company == "OpenAI"
    assert record.user_id == "alice"
    listed = tracker.list_all("alice")
    assert len(listed) == 1
    assert tracker.list_all("bob") == []
    updated = tracker.update_record(
        record.id, "alice", status=ApplicationStatus.INTERVIEW_SCHEDULED
    )
    assert updated.status == ApplicationStatus.INTERVIEW_SCHEDULED
    stats = tracker.get_stats("alice")
    assert stats.total == 1
    assert stats.interview_scheduled == 1
    tracker.delete(record.id, "alice")
    assert tracker.list_all("alice") == []


def test_add_from_jd(isolated_settings):
    store = DocumentStore()
    jd = JobDescriptionData(
        title="ML Engineer",
        company="Acme AI",
        required_skills=["Python", "PyTorch"],
        location="Remote",
    )
    JobDescriptionRepository().save("default", jd)
    tracker = ApplicationTrackerTool(isolated_settings, store)
    app = tracker.add_from_job_description("default")
    assert app.company == "Acme AI"
    assert app.role == "ML Engineer"
    assert app.source == "job_upload"
    assert "Python" in app.notes
