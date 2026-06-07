from db.repositories import CareerProfileRepository
from memory.conversation_memory import CareerProfileMemory, ConversationMemory


def test_conversation_trim_and_history(isolated_settings):
    mem = ConversationMemory("s1", "user1", max_turns=2)
    mem.add_user_message("hello")
    mem.add_assistant_message("hi")
    mem.add_user_message("second")
    mem.add_assistant_message("reply2")
    mem.add_user_message("third")
    history = mem.get_langchain_history()
    assert len(history) <= 4


def test_career_profile_merge(isolated_settings):
    career = CareerProfileMemory("u1")
    career.update(career_goals=["AI Automation Engineer"], skills=["Python"])
    career.update(skills=["python", "LangChain"])
    assert len(career.profile.skills) == 2
    reloaded = CareerProfileRepository().get("u1")
    assert "Python" in reloaded.skills


def test_user_isolation(isolated_settings):
    a = CareerProfileMemory("user_a")
    b = CareerProfileMemory("user_b")
    a.update(resume_summary="AI Engineer resume")
    b.update(resume_summary="Full Stack Developer resume")
    assert CareerProfileRepository().get("user_a").resume_summary == "AI Engineer resume"
    assert CareerProfileRepository().get("user_b").resume_summary == "Full Stack Developer resume"
