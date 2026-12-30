"""Pydantic schemas for EduAssist AI API requests and responses."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    history: list[ConversationTurn] = Field(default_factory=list, max_length=20)
    preferred_language: Literal["auto", "en", "ta"] = "auto"
    conversation_id: str | None = Field(default=None, max_length=128)

    @field_validator("question")
    @classmethod
    def strip_and_validate(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned


class SourceCitation(BaseModel):
    document_id: int
    title: str
    display_title: str = ""
    filename: str
    effective_date: str | None = None
    evidence: str
    score: float = 0.0


class RetrievedDocumentInfo(BaseModel):
    document_id: int
    title: str
    filename: str
    topic: str
    effective_date: str | None = None
    score: float
    selected: bool
    is_superseded: bool = False
    reason: str | None = None


class ValidationSummary(BaseModel):
    language: Literal["en", "ta"]
    injection_detected: bool = False
    historical_requested: bool = False
    policy_checks: list[str] = Field(default_factory=list)
    missing_info: str | None = None
    citations_verified: bool = True
    version_resolution_note: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceCitation] = Field(default_factory=list)
    status: Literal[
        "answered",
        "not_found",
        "needs_info",
        "blocked_injection_answered",
        "greeting",
    ]
    language: Literal["en", "ta"]
    retrieved_documents: list[RetrievedDocumentInfo] = Field(default_factory=list)
    validation: ValidationSummary
    generation_mode: Literal["gemini", "extractive_fallback", "not_found"]
    warning: str | None = None
    response_time_ms: int = 0


class DocumentMetadata(BaseModel):
    document_id: int
    filename: str
    title: str
    topic: str
    effective_date: str | None = None
    is_superseded: bool = False
    superseded_by: int | None = None
    char_count: int


class DocumentDetail(DocumentMetadata):
    content: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    documents_loaded: int
    embedding_model: str
    embedding_backend: str
    gemini_configured: bool
    gemini_model: str
    generation_mode: Literal["gemini", "extractive_fallback"]
