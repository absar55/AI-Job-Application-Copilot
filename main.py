"""FastAPI application for the AI Job Application Copilot."""

from __future__ import annotations

import logging
import shutil
import uuid
from datetime import date
from pathlib import Path

from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from agents.career_agent import CareerAgent
from config.settings import get_settings
from db.connection import init_db
from db.repositories import CoverLetterRepository
from memory.conversation_memory import CareerProfileMemory, MemoryManager, create_memory_manager
from models.schemas import (
    AnalyzeRequest,
    ApplicationRecord,
    ApplicationStats,
    ApplicationStatus,
    CareerProfile,
    ChatRequest,
    ChatResponse,
    CoverLetter,
    DocumentUploadResponse,
    InterviewPrep,
    JobDescriptionData,
    MockInterviewSession,
    ResumeData,
)
from services.mock_interview import MockInterviewService
from services.profile_sync import sync_profile_from_jd, sync_profile_from_resume
from services.document_store import get_document_store
from tools.application_tracker import ApplicationTrackerTool
from tools.cover_letter_generator import CoverLetterGeneratorTool
from tools.interview_coach import InterviewCoachTool
from tools.jd_analyzer import JobDescriptionAnalyzerTool
from tools.match_analyzer import MatchAnalyzerTool
from tools.resume_analyzer import ResumeAnalyzerTool
from tools.skill_gap_analyzer import SkillGapAnalyzerTool
from retrievers.career_retriever import CareerRetriever
from utils.llm import get_chat_model

load_dotenv()
settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db(settings)
    logger.info("SQLite database initialized at %s", settings.memory_dir.parent / "copilot.db")
    yield


app = FastAPI(
    title="AI Job Application Copilot",
    description="Agentic career assistant with memory, RAG, and tools",
    version="0.2.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_sessions: dict[str, MemoryManager] = {}
_agents: dict[str, CareerAgent] = {}
STATIC_DIR = Path(__file__).resolve().parent / "static"


def _require_api_key() -> None:
    if not settings.api_key_set:
        raise HTTPException(
            status_code=503,
            detail="GOOGLE_API_KEY not configured. Set it in .env",
        )


async def _save_upload(upload: UploadFile) -> Path:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    dest = settings.upload_dir / f"{uuid.uuid4()}_{upload.filename}"
    with dest.open("wb") as f:
        shutil.copyfileobj(upload.file, f)
    return dest


if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def serve_ui() -> FileResponse:
    """Career Copilot web UI."""
    index = STATIC_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="UI not found. Missing static/index.html")
    return FileResponse(index)


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {"status": "ok", "api_key_set": settings.api_key_set}


@app.post("/resume/upload", response_model=DocumentUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    user_id: str = Form("default"),
) -> DocumentUploadResponse:
    _require_api_key()
    path = await _save_upload(file)
    try:
        llm = get_chat_model()
        retriever = CareerRetriever(user_id, settings)
        tool = ResumeAnalyzerTool(llm, get_document_store(), retriever)
        data = tool.analyze_file(path, user_id=user_id)
        sync_profile_from_resume(user_id, data, memory_dir=settings.memory_dir)
        return DocumentUploadResponse(
            document_id=str(uuid.uuid4()),
            message="Resume analyzed. Career profile updated from your CV.",
            structured_data=data,
        )
    except Exception as exc:
        logger.exception("resume upload failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/job/upload", response_model=DocumentUploadResponse)
async def upload_job(
    file: UploadFile = File(...),
    user_id: str = Form("default"),
) -> DocumentUploadResponse:
    _require_api_key()
    path = await _save_upload(file)
    try:
        llm = get_chat_model()
        retriever = CareerRetriever(user_id, settings)
        tool = JobDescriptionAnalyzerTool(llm, get_document_store(), retriever)
        data = tool.analyze_file(path, user_id=user_id)
        sync_profile_from_jd(user_id, data, memory_dir=settings.memory_dir)
        return DocumentUploadResponse(
            document_id=str(uuid.uuid4()),
            message="Job description analyzed. Career profile updated. You can track this role in Applications.",
            structured_data=data,
        )
    except Exception as exc:
        logger.exception("job upload failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/chat", response_model=ChatResponse)
def post_chat(body: ChatRequest) -> ChatResponse:
    _require_api_key()
    try:
        session_key = body.session_id or body.user_id
        memory = _sessions.get(session_key) or create_memory_manager(
            user_id=body.user_id, session_id=body.session_id
        )
        _sessions[session_key] = memory
        if body.user_id not in _agents:
            _agents[body.user_id] = CareerAgent(user_id=body.user_id)
        reply, tools_used = _agents[body.user_id].chat(body.message, memory)
        return ChatResponse(reply=reply, session_id=memory.session_id, tools_used=tools_used)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("chat failed user=%s", body.user_id)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/documents/context")
def get_documents_context(user_id: str = "default") -> dict:
    """Company/role from uploaded job description for the UI."""
    return get_document_store().get_job_context(user_id)


@app.post("/analyze")
def post_analyze(body: AnalyzeRequest) -> dict:
    _require_api_key()
    try:
        llm = get_chat_model()
        store = get_document_store()
        if body.analysis_type == "match":
            result = MatchAnalyzerTool(llm, store).analyze(user_id=body.user_id)
            return result.model_dump()
        if body.analysis_type == "skill_gap":
            ctx = store.get_job_context(body.user_id)
            target = body.target_role or ctx.get("role") or ctx.get("company") or ""
            career_mem = CareerProfileMemory(body.user_id, persist_dir=settings.memory_dir)
            result = SkillGapAnalyzerTool(llm, store, career_mem).analyze(
                user_id=body.user_id,
                target_role=target,
                job_description=body.job_description,
            )
            return result.model_dump()
        raise HTTPException(status_code=400, detail="analysis_type must be match or skill_gap")
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("analyze failed type=%s", body.analysis_type)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/cover-letter", response_model=CoverLetter)
def post_cover_letter(
    user_id: str = Form("default"),
    instructions: str = Form(""),
    company: str = Form(""),
    role: str = Form(""),
) -> CoverLetter:
    _require_api_key()
    try:
        tool = CoverLetterGeneratorTool(get_chat_model(), get_document_store())
        letter = tool.generate(
            company=company,
            role=role,
            user_id=user_id,
            user_instructions=instructions,
        )
        CoverLetterRepository().save(user_id, letter)
        return letter
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("cover letter failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/interview", response_model=InterviewPrep)
def post_interview(
    user_id: str = Form("default"),
    context: str = Form(""),
    role: str = Form(""),
    company: str = Form(""),
) -> InterviewPrep:
    _require_api_key()
    try:
        tool = InterviewCoachTool(get_chat_model(), get_document_store())
        return tool.prepare(role, company, user_id=user_id, user_context=context)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("interview prep failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _tracker() -> ApplicationTrackerTool:
    return ApplicationTrackerTool(settings, get_document_store())


@app.post("/applications", response_model=ApplicationRecord)
def post_application(
    user_id: str = Form("default"),
    company: str = Form(""),
    role: str = Form(""),
    status: ApplicationStatus = Form(ApplicationStatus.APPLIED),
    notes: str = Form(""),
    interview_date: str = Form(""),
) -> ApplicationRecord:
    try:
        tracker = _tracker()
        store = get_document_store()
        if not company or not role:
            company, role = store.require_job_context(user_id)
        interview = date.fromisoformat(interview_date[:10]) if interview_date else None
        return tracker.add(
            company=company,
            role=role,
            user_id=user_id,
            status=status,
            notes=notes,
            interview_date=interview,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/applications/from-job", response_model=ApplicationRecord)
def post_application_from_job(
    user_id: str = Form("default"),
    include_match_score: str = Form("false"),
) -> ApplicationRecord:
    """Add application from the uploaded job description."""
    _require_api_key()
    try:
        tracker = _tracker()
        store = get_document_store()
        jd = store.get_job_description(user_id)
        if not jd:
            raise ValueError("Upload a job description first.")
        dup = tracker.find_duplicate(user_id, jd.company or "", jd.title or "")
        if dup:
            return dup
        match_score = None
        if include_match_score.lower() in ("true", "1", "yes") and store.get_resume(user_id):
            match_score = MatchAnalyzerTool(get_chat_model(), store).analyze(user_id=user_id).match_score
        return tracker.add_from_job_description(
            user_id, jd, document_store=store, match_score=match_score
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("add application from job failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/applications", response_model=list[ApplicationRecord])
def get_applications(user_id: str = "default") -> list[ApplicationRecord]:
    return _tracker().list_all(user_id)


@app.get("/applications/stats", response_model=ApplicationStats)
def get_application_stats(user_id: str = "default") -> ApplicationStats:
    return _tracker().get_stats(user_id)


@app.get("/applications/upcoming", response_model=list[ApplicationRecord])
def get_upcoming_interviews(user_id: str = "default") -> list[ApplicationRecord]:
    return _tracker().upcoming_interviews(user_id)


@app.patch("/applications/{application_id}", response_model=ApplicationRecord)
def patch_application(
    application_id: str,
    user_id: str = Form("default"),
    status: str = Form(""),
    notes: str = Form(""),
    interview_date: str = Form(""),
) -> ApplicationRecord:
    try:
        tracker = _tracker()
        interview = date.fromisoformat(interview_date[:10]) if interview_date else None
        status_enum = ApplicationStatus(status) if status else None
        return tracker.update_record(
            application_id,
            user_id,
            status=status_enum,
            notes=notes or None,
            interview_date=interview,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/applications/{application_id}")
def delete_application(application_id: str, user_id: str = "default") -> dict[str, str]:
    try:
        _tracker().delete(application_id, user_id)
        return {"message": "Application removed"}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/career-profile/sync", response_model=CareerProfile)
def sync_career_profile(user_id: str = Form("default")) -> CareerProfile:
    """Re-sync career profile from uploaded resume and job description."""
    store = get_document_store()
    resume = store.get_resume(user_id)
    jd = store.get_job_description(user_id)
    if not resume and not jd:
        raise HTTPException(
            status_code=400,
            detail="Upload a resume and/or job description first.",
        )
    if resume:
        sync_profile_from_resume(user_id, resume, memory_dir=settings.memory_dir)
    if jd:
        sync_profile_from_jd(user_id, jd, memory_dir=settings.memory_dir)
    return CareerProfileMemory(user_id, persist_dir=settings.memory_dir).profile


@app.get("/career-profile", response_model=CareerProfile)
def get_career_profile(user_id: str = "default") -> CareerProfile:
    return CareerProfileMemory(user_id, persist_dir=settings.memory_dir).profile


@app.post("/career-profile/display-name", response_model=CareerProfile)
def set_profile_display_name(
    user_id: str = Form(...),
    display_name: str = Form(...),
) -> CareerProfile:
    """Register a device profile display name into server-side career memory."""
    name = display_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="display_name is required")
    mem = CareerProfileMemory(user_id, persist_dir=settings.memory_dir)
    mem.update(full_name=name)
    return mem.profile


@app.get("/cover-letters", response_model=list[CoverLetter])
def list_cover_letters(user_id: str = "default") -> list[CoverLetter]:
    return CoverLetterRepository().list_for_user(user_id)


@app.post("/interview/session/start", response_model=MockInterviewSession)
def start_mock_interview(
    user_id: str = Form("default"),
    context: str = Form(""),
    role: str = Form(""),
    company: str = Form(""),
) -> MockInterviewSession:
    _require_api_key()
    try:
        svc = MockInterviewService(get_chat_model(), get_document_store())
        return svc.start(user_id=user_id, role=role, company=company, context=context)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("mock interview start failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/interview/session/{session_id}/answer")
def submit_mock_answer(
    session_id: str,
    user_id: str = Form("default"),
    answer: str = Form(...),
) -> dict:
    _require_api_key()
    try:
        svc = MockInterviewService(get_chat_model(), get_document_store())
        return svc.submit_answer(session_id, user_id, answer)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("mock interview answer failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/interview/sessions")
def list_interview_sessions(user_id: str = "default") -> list[dict]:
    return MockInterviewService(get_chat_model(), get_document_store()).list_sessions(user_id)


@app.get("/interview/sessions/{session_id}")
def get_interview_session(session_id: str, user_id: str = "default") -> dict:
    try:
        return MockInterviewService(get_chat_model(), get_document_store()).get_session_detail(
            session_id, user_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def run() -> None:
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    run()
