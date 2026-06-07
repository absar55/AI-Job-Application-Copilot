"""Career agent with fast chat + optional tool-calling."""

from __future__ import annotations

import json
import logging
from typing import Any

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import StructuredTool

from agents.chat_router import needs_rag, needs_tools
from config.settings import Settings, get_settings
from memory.conversation_memory import CareerProfileMemory, MemoryManager
from models.schemas import ApplicationStatus
from prompts.career_agent_prompt import build_agent_system_message, get_tool_description
from prompts.system_prompt import build_chat_system_message
from retrievers.career_retriever import CareerRetriever
from services.document_store import DocumentStore, get_document_store
from tools.application_tracker import ApplicationTrackerTool
from tools.company_research import CompanyResearchTool
from tools.cover_letter_generator import CoverLetterGeneratorTool
from tools.interview_coach import InterviewCoachTool
from tools.jd_analyzer import JobDescriptionAnalyzerTool
from tools.match_analyzer import MatchAnalyzerTool
from tools.resume_analyzer import ResumeAnalyzerTool
from tools.skill_gap_analyzer import SkillGapAnalyzerTool
from utils.llm import get_chat_model

logger = logging.getLogger(__name__)

MEMORY_UPDATE_KEYS = frozenset(
    {
        "career_goals",
        "preferred_roles",
        "preferred_locations",
        "technologies",
        "skills",
        "resume_summary",
        "full_name",
        "email",
        "phone",
        "latest_role",
        "years_of_experience",
        "education_summary",
        "certifications",
        "target_company",
        "target_role",
    }
)

MAX_HISTORY_MESSAGES = 10

AGENT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", "{agent_system}"),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ]
)


def _sanitize_chat_history(history: list[BaseMessage]) -> list[BaseMessage]:
    """Gemini requires alternating user/model messages."""
    if not history:
        return []
    cleaned: list[BaseMessage] = []
    for msg in history:
        if cleaned and type(msg) is type(cleaned[-1]):
            prev = cleaned[-1]
            if isinstance(msg, HumanMessage) and isinstance(prev, HumanMessage):
                cleaned[-1] = HumanMessage(content=f"{prev.content}\n{msg.content}")
            elif isinstance(msg, AIMessage) and isinstance(prev, AIMessage):
                cleaned[-1] = AIMessage(content=f"{prev.content}\n{msg.content}")
            else:
                cleaned.append(msg)
        else:
            cleaned.append(msg)
    if cleaned and isinstance(cleaned[0], AIMessage):
        cleaned = cleaned[1:]
    return cleaned[-MAX_HISTORY_MESSAGES:]


def _parse_status(value: str | None) -> ApplicationStatus:
    if not value:
        return ApplicationStatus.APPLIED
    try:
        return ApplicationStatus(value)
    except ValueError:
        return ApplicationStatus.APPLIED


class CareerAgent:
    """Orchestrates tool selection, memory, and RAG for career assistance."""

    def __init__(
        self,
        user_id: str = "default",
        *,
        llm: BaseChatModel | None = None,
        settings: Settings | None = None,
        document_store: DocumentStore | None = None,
    ) -> None:
        self.user_id = user_id
        self.settings = settings or get_settings()
        self.llm = llm or get_chat_model(self.settings)
        self.document_store = document_store or get_document_store()
        self._retriever: CareerRetriever | None = None
        self._init_retriever()
        self._resume_tool = ResumeAnalyzerTool(self.llm, self.document_store, self._retriever)
        self._jd_tool = JobDescriptionAnalyzerTool(self.llm, self.document_store, self._retriever)
        self._match_tool = MatchAnalyzerTool(self.llm, self.document_store)
        career_mem = CareerProfileMemory(user_id, persist_dir=self.settings.memory_dir)
        self._skill_gap_tool = SkillGapAnalyzerTool(
            self.llm, self.document_store, career_memory=career_mem
        )
        self._interview_tool = InterviewCoachTool(self.llm, self.document_store)
        self._app_tracker = ApplicationTrackerTool(self.settings, self.document_store)
        self._company_tool = CompanyResearchTool(self.llm)
        self._cover_letter_tool = CoverLetterGeneratorTool(self.llm, self.document_store)
        self._tools = self._build_langchain_tools()
        self._executor: AgentExecutor | None = None

    def _init_retriever(self) -> None:
        try:
            self._retriever = CareerRetriever(self.user_id, self.settings)
        except Exception as exc:
            logger.warning("Career retriever unavailable: %s", exc)
            self._retriever = None

    def _safe_retrieve(self, query: str, k: int = 3) -> str:
        if not self._retriever:
            return ""
        try:
            return self._retriever.retrieve_formatted(query, k=k)
        except Exception as exc:
            logger.warning("retrieval failed: %s", exc)
            return ""

    def _get_executor(self) -> AgentExecutor | None:
        if self._executor is not None:
            return self._executor
        try:
            agent = create_tool_calling_agent(self.llm, self._tools, AGENT_PROMPT)
            self._executor = AgentExecutor(
                agent=agent,
                tools=self._tools,
                verbose=False,
                max_iterations=4,
                handle_parsing_errors=True,
                return_intermediate_steps=True,
            )
        except Exception as exc:
            logger.warning("tool-calling agent unavailable: %s", exc)
            self._executor = None
        return self._executor

    def _build_langchain_tools(self) -> list[StructuredTool]:
        uid = self.user_id

        def resume_analyzer(resume_text: str) -> str:
            data = self._resume_tool.analyze_text(resume_text, user_id=uid)
            return data.model_dump_json()

        def jd_analyzer(jd_text: str) -> str:
            data = self._jd_tool.analyze_text(jd_text, user_id=uid)
            return data.model_dump_json()

        def match_analyzer(query: str = "") -> str:
            data = self._match_tool.analyze(user_id=uid)
            return data.model_dump_json()

        def skill_gap_analyzer(target_role: str = "") -> str:
            data = self._skill_gap_tool.analyze(user_id=uid, target_role=target_role)
            return data.model_dump_json()

        def interview_coach(role: str, company: str = "", context: str = "") -> str:
            data = self._interview_tool.prepare(role, company, user_id=uid, user_context=context)
            return data.model_dump_json()

        def application_tracker(action: str, payload: str = "{}") -> str:
            params = json.loads(payload) if payload else {}
            if action == "list":
                records = self._app_tracker.list_all(user_id=uid)
                return json.dumps([r.model_dump(mode="json") for r in records])
            if action == "upcoming":
                records = self._app_tracker.upcoming_interviews(user_id=uid)
                return json.dumps([r.model_dump(mode="json") for r in records])
            if action == "add":
                record = self._app_tracker.add(
                    company=params.get("company", ""),
                    role=params.get("role", ""),
                    user_id=uid,
                    status=_parse_status(params.get("status")),
                    notes=params.get("notes", ""),
                )
                return record.model_dump_json()
            return json.dumps({"error": f"Unknown action: {action}"})

        def company_research(company: str, role: str = "") -> str:
            data = self._company_tool.research(company, role)
            return data.model_dump_json()

        def cover_letter_generator(company: str, role: str, instructions: str = "") -> str:
            data = self._cover_letter_tool.generate(
                company, role, user_id=uid, user_instructions=instructions
            )
            return data.model_dump_json()

        def career_retriever(query: str) -> str:
            return self._safe_retrieve(query) or "No documents found."

        def update_career_memory(update_json: str) -> str:
            mem = CareerProfileMemory(uid, persist_dir=self.settings.memory_dir)
            params = json.loads(update_json) if update_json else {}
            filtered = {k: v for k, v in params.items() if k in MEMORY_UPDATE_KEYS}
            profile = mem.update(**filtered)
            return profile.model_dump_json()

        specs: list[tuple[str, Any]] = [
            ("resume_analyzer", resume_analyzer),
            ("jd_analyzer", jd_analyzer),
            ("match_analyzer", match_analyzer),
            ("skill_gap_analyzer", skill_gap_analyzer),
            ("interview_coach", interview_coach),
            ("application_tracker", application_tracker),
            ("company_research", company_research),
            ("cover_letter_generator", cover_letter_generator),
            ("career_retriever", career_retriever),
            ("update_career_memory", update_career_memory),
        ]
        return [
            StructuredTool.from_function(
                func=func, name=name, description=get_tool_description(name)
            )
            for name, func in specs
        ]

    def _direct_chat(
        self,
        message: str,
        system_message: str,
        chat_history: list[BaseMessage],
    ) -> str:
        messages: list[BaseMessage] = [SystemMessage(content=system_message)]
        messages.extend(chat_history)
        messages.append(HumanMessage(content=message))
        response = self.llm.invoke(messages)
        content = response.content
        if isinstance(content, list):
            return "".join(
                block.get("text", str(block)) if isinstance(block, dict) else str(block)
                for block in content
            )
        return str(content)

    def _run_agent(
        self,
        message: str,
        agent_system: str,
        chat_history: list[BaseMessage],
    ) -> tuple[str, list[str]]:
        executor = self._get_executor()
        if executor is None:
            return self._direct_chat(message, agent_system, chat_history), []

        try:
            result = executor.invoke(
                {
                    "input": message,
                    "agent_system": agent_system,
                    "chat_history": chat_history,
                }
            )
            reply = result.get("output", "I could not generate a response.")
            return reply, self._extract_tools_used(result)
        except Exception:
            logger.exception("agent executor failed, using direct chat")
            return self._direct_chat(message, agent_system, chat_history), []

    def chat(self, message: str, memory: MemoryManager) -> tuple[str, list[str]]:
        ctx = memory.get_agent_context()
        documents_context = self.document_store.format_for_chat_context(self.user_id)
        doc_ctx = self.document_store.get_job_context(self.user_id)
        has_docs = bool(doc_ctx.get("has_resume") or doc_ctx.get("has_jd"))

        retrieved = ""
        if needs_rag(message, has_docs):
            retrieved = self._safe_retrieve(message, k=3)

        history = _sanitize_chat_history(list(ctx["chat_history"]))
        use_tools = needs_tools(message)

        if use_tools:
            logger.info("chat mode=agent user=%s", self.user_id)
            system = build_agent_system_message(
                user_id=self.user_id,
                career_profile=str(ctx["career_profile"]),
                documents_context=documents_context,
                retrieved_context=retrieved or "See uploaded documents above.",
                conversation_summary=str(ctx["conversation_summary"]),
            )
            reply, tools_used = self._run_agent(message, system, history)
        else:
            logger.info("chat mode=fast user=%s", self.user_id)
            system = build_chat_system_message(
                user_id=self.user_id,
                career_profile=str(ctx["career_profile"]),
                documents_context=documents_context,
                retrieved_context=retrieved,
                conversation_summary=str(ctx["conversation_summary"]),
            )
            reply = self._direct_chat(message, system, history)
            tools_used = []

        memory.conversation.add_user_message(message)
        memory.conversation.add_assistant_message(reply)
        logger.info("chat done tools=%s", tools_used)
        return reply, tools_used

    @staticmethod
    def _extract_tools_used(result: dict) -> list[str]:
        steps = result.get("intermediate_steps") or []
        names: list[str] = []
        for step in steps:
            if step and hasattr(step[0], "tool"):
                names.append(step[0].tool)
        return names
