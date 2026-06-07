"""Agent module facade."""

from __future__ import annotations

from agents.career_agent import CareerAgent
from memory.conversation_memory import MemoryManager, create_memory_manager


def create_agent(user_id: str = "default") -> CareerAgent:
    return CareerAgent(user_id=user_id)


def chat(
    message: str,
    user_id: str = "default",
    session_id: str | None = None,
) -> tuple[str, str, list[str]]:
    memory = create_memory_manager(user_id=user_id, session_id=session_id)
    agent = CareerAgent(user_id=user_id)
    reply, tools = agent.chat(message, memory)
    return reply, memory.session_id, tools
