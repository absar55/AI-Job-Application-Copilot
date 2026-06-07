"""Prompt templates for the career copilot."""

from prompts.career_agent_prompt import (
    AGENT_ORCHESTRATION,
    COMBINED_AGENT_SYSTEM,
    TOOL_CATALOG,
    build_agent_system_message,
    format_tool_catalog,
    get_executor_prompt,
    get_tool_description,
)
from prompts.cover_letter_prompt import (
    COVER_LETTER_PROMPT,
    build_cover_letter_messages,
    get_cover_letter_prompt,
    parse_cover_letter_response,
)
from prompts.interview_prompt import (
    INTERVIEW_PREP_PROMPT,
    build_interview_messages,
    get_interview_prep_prompt,
    parse_interview_response,
)
from prompts.resume_prompt import (
    RESUME_EXTRACTION_PROMPT,
    build_resume_messages,
    get_resume_extraction_prompt,
    parse_resume_response,
)
from prompts.system_prompt import (
    CAREER_AGENT_CHAT_PROMPT,
    SYSTEM_PROMPT,
    build_system_message,
    get_agent_chat_prompt,
)

__all__ = [
    "AGENT_ORCHESTRATION",
    "CAREER_AGENT_CHAT_PROMPT",
    "COMBINED_AGENT_SYSTEM",
    "SYSTEM_PROMPT",
    "TOOL_CATALOG",
    "build_agent_system_message",
    "build_system_message",
    "format_tool_catalog",
    "get_agent_chat_prompt",
    "get_executor_prompt",
    "get_tool_description",
    "COVER_LETTER_PROMPT",
    "INTERVIEW_PREP_PROMPT",
    "build_cover_letter_messages",
    "get_cover_letter_prompt",
    "parse_cover_letter_response",
    "RESUME_EXTRACTION_PROMPT",
    "build_interview_messages",
    "get_interview_prep_prompt",
    "parse_interview_response",
    "build_resume_messages",
    "get_resume_extraction_prompt",
    "parse_resume_response",
]
