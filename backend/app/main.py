"""FastAPI application for EduAssist AI - Parent Document Assistant."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, settings
from app.document_loader import PolicyDocument, load_documents
from app.embeddings import EmbeddingIndex
from app.generator import GroundedGenerator
from app.policy_validator import (
    analyze_query,
    build_contextual_query,
    evaluate_policies,
    is_casual_greeting,
)
from app.retriever import PolicyRetriever
from app.schemas import (
    ChatRequest,
    ChatResponse,
    DocumentDetail,
    DocumentMetadata,
    HealthResponse,
    ValidationSummary,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


class EduAssistEngine:
    """Self-contained RAG pipeline instance for FastAPI and evaluation scripts."""

    def __init__(self, app_settings: Settings, force_lexical_fallback: bool = False) -> None:
        self.settings = app_settings
        self.documents: list[PolicyDocument] = load_documents(app_settings.documents_dir)
        self.doc_map: dict[int, PolicyDocument] = {d.document_id: d for d in self.documents}
        self.index = EmbeddingIndex(
            documents=self.documents,
            model_name=app_settings.embedding_model,
            cache_dir=app_settings.cache_dir,
            force_fallback=force_lexical_fallback,
        )
        self.retriever = PolicyRetriever(
            index=self.index,
            top_k=app_settings.top_k,
            relevance_threshold=app_settings.relevance_threshold,
        )
        self.generator = GroundedGenerator(app_settings)

    def answer(
        self,
        question: str,
        history: list[dict] | None = None,
        preferred_language: str = "auto",
    ) -> ChatResponse:
        start = time.perf_counter()
        raw_analysis = analyze_query(question)
        target_lang = (
            preferred_language
            if preferred_language in {"en", "ta"}
            else raw_analysis.language
        )

        # Friendly reply for pure greetings (without citing any policy document).
        if is_casual_greeting(question):
            greeting_text = (
                "வணக்கம்! EduAssist AI-க்கு வரவேற்கிறோம். கற்றல் திட்டங்கள், பணம் திரும்பப் பெறுதல் (refund), வழிகாட்டி அமர்வுகள் (mentorship) அல்லது சாதன ஆதரவு குறித்து கேளுங்கள்."
                if target_lang == "ta"
                else "Hello! Welcome to EduAssist AI. Ask me anything about learning plans, refunds, mentorship, or device support."
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return ChatResponse(
                answer=greeting_text,
                sources=[],
                status="greeting",
                language=target_lang,  # type: ignore[arg-type]
                retrieved_documents=[],
                validation=ValidationSummary(
                    language=target_lang,  # type: ignore[arg-type]
                    citations_verified=True,
                ),
                generation_mode="not_found",
                response_time_ms=elapsed_ms,
            )

        effective_query, used_context = build_contextual_query(question, history)
        analysis = analyze_query(effective_query) if used_context else raw_analysis
        analysis.language = target_lang

        retrieval = self.retriever.retrieve(effective_query, analysis)
        eval_input = effective_query if used_context else question
        policy_eval = evaluate_policies(eval_input, retrieval.selected_documents, analysis)
        gen = self.generator.generate(
            question=question,
            retrieved_docs=retrieval.selected_documents,
            score_map=retrieval.score_map,
            analysis=analysis,
            policy_eval=policy_eval,
            history=history,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        return ChatResponse(
            answer=gen.answer,
            sources=gen.sources,
            status=gen.status,  # type: ignore[arg-type]
            language=target_lang,  # type: ignore[arg-type]
            retrieved_documents=retrieval.audit_trail,
            validation=ValidationSummary(
                language=target_lang,  # type: ignore[arg-type]
                injection_detected=analysis.injection_detected,
                historical_requested=analysis.historical_requested,
                policy_checks=policy_eval.checks,
                missing_info=gen.missing_info,
                citations_verified=gen.citations_verified,
                version_resolution_note=retrieval.version_resolution_note,
            ),
            generation_mode=gen.generation_mode,  # type: ignore[arg-type]
            warning=gen.warning,
            response_time_ms=elapsed_ms,
        )


def create_app(app_settings: Settings | None = None, engine: EduAssistEngine | None = None) -> FastAPI:
    active_settings = app_settings or settings

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if engine is not None:
            app.state.engine = engine
        else:
            logger.info("Initializing EduAssist AI RAG engine...")
            app.state.engine = EduAssistEngine(active_settings)
            logger.info(
                "Ready: %d docs | embeddings=%s (%s) | gemini_configured=%s",
                len(app.state.engine.documents),
                app.state.engine.index.backend_name,
                app.state.engine.index.active_model_name,
                active_settings.gemini_configured,
            )
        yield

    app = FastAPI(
        title="EduAssist AI API",
        description="Grounded RAG Parent Document Assistant",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    def _get_engine() -> EduAssistEngine:
        eng = getattr(app.state, "engine", None)
        if eng is None:
            raise HTTPException(status_code=503, detail="RAG engine is not initialized.")
        return eng

    @app.get("/health", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        eng = _get_engine()
        return HealthResponse(
            status="ok" if eng.documents else "degraded",
            service=f"{active_settings.app_name} - {active_settings.app_subtitle}",
            documents_loaded=len(eng.documents),
            embedding_model=eng.index.active_model_name,
            embedding_backend=eng.index.backend_name,
            gemini_configured=active_settings.gemini_configured,
            gemini_model=active_settings.gemini_model,
            generation_mode="gemini" if active_settings.gemini_configured else "extractive_fallback",
        )

    @app.get("/api/documents", response_model=list[DocumentMetadata])
    def list_documents() -> list[DocumentMetadata]:
        eng = _get_engine()
        return [
            DocumentMetadata(
                document_id=doc.document_id,
                filename=doc.filename,
                title=doc.title,
                topic=doc.topic,
                effective_date=doc.effective_date,
                is_superseded=doc.is_superseded,
                superseded_by=doc.superseded_by,
                char_count=len(doc.content),
            )
            for doc in eng.documents
        ]

    @app.get("/api/documents/{document_id}", response_model=DocumentDetail)
    def get_document(document_id: int) -> DocumentDetail:
        eng = _get_engine()
        doc = eng.doc_map.get(document_id)
        if doc is None:
            raise HTTPException(
                status_code=404,
                detail=f"Document with id {document_id} was not found.",
            )
        return DocumentDetail(
            document_id=doc.document_id,
            filename=doc.filename,
            title=doc.title,
            topic=doc.topic,
            effective_date=doc.effective_date,
            is_superseded=doc.is_superseded,
            superseded_by=doc.superseded_by,
            char_count=len(doc.content),
            content=doc.content,
        )

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        eng = _get_engine()
        try:
            history_dicts = [t.model_dump() for t in request.history]
            return eng.answer(
                request.question,
                history=history_dicts,
                preferred_language=request.preferred_language,
            )
        except Exception as exc:
            logger.exception("Chat processing failed: %s", exc)
            raise HTTPException(
                status_code=500,
                detail="Something went wrong. Please try again.",
            ) from exc

    return app


app = create_app()
