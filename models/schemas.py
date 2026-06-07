"""Pydantic schemas for structured outputs across tools, agents, and API."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ApplicationStatus(StrEnum):
    """Lifecycle status for a job application."""

    APPLIED = "Applied"
    INTERVIEW_SCHEDULED = "Interview Scheduled"
    REJECTED = "Rejected"
    OFFER_RECEIVED = "Offer Received"
    WITHDRAWN = "Withdrawn"


class ExperienceEntry(BaseModel):
    """Single work experience item extracted from a resume."""

    title: str = ""
    company: str = ""
    location: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    description: str = ""
    highlights: list[str] = Field(default_factory=list)


class EducationEntry(BaseModel):
    """Education record from a resume."""

    degree: str = ""
    institution: str = ""
    field_of_study: str | None = None
    graduation_year: str | None = None
    gpa: str | None = None


class ProjectEntry(BaseModel):
    """Project portfolio entry."""

    name: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)
    url: str | None = None


class ResumeData(BaseModel):
    """Structured resume analysis output."""

    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    years_of_experience: float | None = None
    raw_text: str | None = Field(default=None, description="Original extracted text for RAG")


class JobDescriptionData(BaseModel):
    """Structured job description analysis output."""

    title: str = ""
    company: str = ""
    location: str | None = None
    employment_type: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    experience_requirements: str = ""
    education_requirements: str | None = None
    salary_range: str | None = None
    keywords: list[str] = Field(default_factory=list)
    raw_text: str | None = Field(default=None, description="Original JD text for RAG")


class MatchAnalysis(BaseModel):
    """Resume vs job description comparison."""

    match_score: float = Field(ge=0.0, le=100.0, description="Overall fit percentage")
    missing_skills: list[str] = Field(default_factory=list)
    matching_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    summary: str = ""
    recommendations: list[str] = Field(default_factory=list)


class SkillGapItem(BaseModel):
    """A single skill gap with learning guidance."""

    skill: str
    priority: str = Field(default="medium", description="high | medium | low")
    reason: str = ""
    resources: list[str] = Field(default_factory=list)


class SkillGapAnalysis(BaseModel):
    """Skill gap analyzer structured output."""

    target_role: str = ""
    current_skills: list[str] = Field(default_factory=list)
    gaps: list[SkillGapItem] = Field(default_factory=list)
    technologies_to_learn: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    learning_roadmap: list[str] = Field(default_factory=list)
    summary: str = ""


class InterviewQuestion(BaseModel):
    """Single interview question with coaching metadata."""

    category: str = Field(description="technical | behavioral | company")
    question: str
    suggested_answer: str = ""
    tips: list[str] = Field(default_factory=list)
    difficulty: str = Field(default="medium", description="easy | medium | hard")


class InterviewPrep(BaseModel):
    """Full interview preparation package."""

    role: str = ""
    company: str = ""
    technical_questions: list[InterviewQuestion] = Field(default_factory=list)
    behavioral_questions: list[InterviewQuestion] = Field(default_factory=list)
    company_questions: list[InterviewQuestion] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    learning_resources: list[str] = Field(default_factory=list)
    preparation_notes: str = ""


class CoverLetter(BaseModel):
    """Generated cover letter."""

    company: str = ""
    role: str = ""
    salutation: str = "Dear Hiring Manager,"
    body_paragraphs: list[str] = Field(default_factory=list)
    closing: str = "Sincerely,"
    full_text: str = ""
    ats_keywords: list[str] = Field(default_factory=list)


class ApplicationRecord(BaseModel):
    """Tracked job application."""

    id: str = Field(description="Unique application identifier")
    user_id: str = "default"
    company: str
    role: str
    status: ApplicationStatus = ApplicationStatus.APPLIED
    applied_date: date | None = None
    interview_date: date | None = None
    job_url: str | None = None
    notes: str = ""
    match_score: float | None = None
    source: str = Field(default="manual", description="manual | job_upload")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("applied_date", "interview_date", mode="before")
    @classmethod
    def parse_date(cls, value: Any) -> date | None:
        if value is None or value == "":
            return None
        if isinstance(value, date):
            return value
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, str):
            return date.fromisoformat(value[:10])
        return value


class CompanyResearch(BaseModel):
    """Company research structured output."""

    company: str = ""
    overview: str = ""
    products: list[str] = Field(default_factory=list)
    industry: str = ""
    recent_news: list[str] = Field(default_factory=list)
    role_context: str = ""
    culture_notes: str = ""
    sources_note: str = Field(
        default="",
        description="Placeholder for future search API citations",
    )


class CareerProfile(BaseModel):
    """Persistent user career profile and memory."""

    user_id: str = "default"
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    latest_role: str | None = None
    years_of_experience: float | None = None
    education_summary: str = ""
    certifications: list[str] = Field(default_factory=list)
    career_goals: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    resume_summary: str = ""
    target_company: str | None = None
    target_role: str | None = None
    target_companies: list[str] = Field(default_factory=list)
    learning_progress: list[str] = Field(default_factory=list)
    interview_history_count: int = 0
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class InterviewEvaluation(BaseModel):
    """Evaluation of a user's interview answer."""

    overall_score: float = Field(ge=0.0, le=100.0)
    technical_accuracy: float = Field(ge=0.0, le=100.0, default=0.0)
    communication: float = Field(ge=0.0, le=100.0, default=0.0)
    completeness: float = Field(ge=0.0, le=100.0, default=0.0)
    relevance: float = Field(ge=0.0, le=100.0, default=0.0)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    summary: str = ""


class MockInterviewSession(BaseModel):
    """Active or completed mock interview."""

    id: str
    user_id: str
    role: str
    company: str = ""
    status: str = "active"
    current_index: int = 0
    total_questions: int = 0
    current_question: InterviewQuestion | None = None


class ApplicationStats(BaseModel):
    """Summary counts for the application tracker dashboard."""

    total: int = 0
    applied: int = 0
    interview_scheduled: int = 0
    rejected: int = 0
    offer_received: int = 0
    withdrawn: int = 0
    upcoming_interviews: int = 0


class ChatMessage(BaseModel):
    """Single conversation turn."""

    role: str = Field(description="user | assistant | system")
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    """POST /chat request body."""

    message: str
    user_id: str = "default"
    session_id: str | None = None


class ChatResponse(BaseModel):
    """POST /chat response body."""

    reply: str
    session_id: str
    tools_used: list[str] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    """POST /analyze request for match or skill gap."""

    analysis_type: str = Field(description="match | skill_gap")
    user_id: str = "default"
    job_description: str | None = None
    target_role: str | None = None


class DocumentUploadResponse(BaseModel):
    """Response after resume or JD upload."""

    document_id: str
    message: str
    structured_data: ResumeData | JobDescriptionData | None = None
