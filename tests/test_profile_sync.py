from models.schemas import ExperienceEntry, ResumeData
from memory.conversation_memory import CareerProfileMemory
from services.profile_sync import sync_profile_from_resume


def test_sync_profile_from_resume(isolated_settings):
    resume = ResumeData(
        full_name="Jane Doe",
        email="jane@example.com",
        skills=["Python", "LangChain"],
        experience=[ExperienceEntry(title="AI Engineer", company="TechCo")],
        summary="AI engineer with 5 years experience.",
        years_of_experience=5.0,
    )
    sync_profile_from_resume("u1", resume)
    profile = CareerProfileMemory("u1").profile
    assert profile.full_name == "Jane Doe"
    assert "Python" in profile.skills
    assert profile.latest_role == "AI Engineer"
    assert profile.years_of_experience == 5.0
