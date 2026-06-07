from models.schemas import ApplicationRecord, ApplicationStatus, MatchAnalysis, ResumeData


def test_resume_data_defaults():
    r = ResumeData()
    assert r.skills == []
    assert r.experience == []


def test_match_score_bounds():
    m = MatchAnalysis(match_score=85.0, summary="Good fit")
    assert m.match_score == 85.0


def test_application_status_values():
    assert ApplicationStatus.APPLIED.value == "Applied"
    record = ApplicationRecord(id="1", company="OpenAI", role="AI Engineer")
    assert record.status == ApplicationStatus.APPLIED
