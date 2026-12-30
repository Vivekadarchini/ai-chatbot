"""FastAPI application for EduAssist AI - Domain-Specific Parent Policy Assistant."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, settings
from app.context_memory import ContextMemoryStore
from app.document_loader import PolicyDocument, load_documents
from app.embeddings import EmbeddingIndex
from app.entity_extractor import extract_entities, merge_entities
from app.generator import GroundedGenerator
from app.intent_classifier import FineTunedIntentClassifier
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
    """
    Hybrid domain-specific RAG pipeline combining:
      - Multilingual SentenceTransformer embeddings
      - BM25 lexical retrieval
      - Fine-tuned multilingual intent classifier (when weights exist)
      - Multilingual entity extraction (digits + written EN/TA/Tanglish words)
      - Per-conversation structured contextual memory (with correction support)
      - Deterministic numerical policy validation & citation grounding
      - Gemini API generation with resilient extractive fallback
    """

    def __init__(
        self,
        app_settings: Settings,
        force_lexical_fallback: bool = False,
        enable_intent_classifier: bool = True,
    ) -> None:
        self.settings = app_settings
        self.documents: list[PolicyDocument] = load_documents(app_settings.documents_dir)
        self.doc_map: dict[int, PolicyDocument] = {d.document_id: d for d in self.documents}
        self.index = EmbeddingIndex(
            documents=self.documents,
            model_name=app_settings.embedding_model,
            cache_dir=app_settings.cache_dir,
            force_fallback=force_lexical_fallback,
        )
        self.intent_classifier = (
            FineTunedIntentClassifier()
            if enable_intent_classifier and not force_lexical_fallback
            else None
        )
        self.retriever = PolicyRetriever(
            index=self.index,
            top_k=app_settings.top_k,
            relevance_threshold=app_settings.relevance_threshold,
        )
        self.memory = ContextMemoryStore()
        self.generator = GroundedGenerator(app_settings)

    def answer(
        self,
        question: str,
        history: list[dict] | None = None,
        preferred_language: str = "auto",
        conversation_id: str | None = None,
    ) -> ChatResponse:
        start = time.perf_counter()
        raw_analysis = analyze_query(question)
        target_lang = (
            preferred_language
            if preferred_language in {"en", "ta"}
            else raw_analysis.language
        )

        # Friendly reply for pure greetings (zero fake policy citations).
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

        # Per-conversation isolated state & multilingual entity extraction (supports corrections!).
        conv_state = self.memory.get_state(conversation_id=conversation_id, history=history)
        turn_entities = extract_entities(question)
        merged_entities = merge_entities(conv_state.entities, turn_entities)

        effective_query, used_context = build_contextual_query(question, history)
        # If stateful memory holds an active topic and user supplied just an entity correction/value
        # (e.g. "5 days achu." or "Rendu class."), inherit active_topic cleanly without history bleed.
        if not used_context and not raw_analysis.detected_topics and conv_state.active_topic:
            if turn_entities.non_empty():
                effective_query = f"{question} (context: {conv_state.active_topic})"
                used_context = True

        analysis = analyze_query(effective_query) if used_context else raw_analysis
        analysis.language = target_lang

        # Run fine-tuned multilingual intent classification when loaded.
        intent_pred = (
            self.intent_classifier.predict(effective_query)
            if self.intent_classifier and self.intent_classifier.available
            else None
        )
        if intent_pred and intent_pred.available:
            if intent_pred.is_injection:
                analysis.injection_detected = True
            if intent_pred.is_historical:
                analysis.historical_requested = True

        retrieval = self.retriever.retrieve(effective_query, analysis, intent_pred=intent_pred)

        # Pass merged entities ONLY when staying inside the same policy topic (or standalone turn)
        # so refund numbers from an earlier topic never leak into an unrelated topic.
        selected_topics = {d.topic for d in retrieval.selected_documents}
        eval_entities = (
            merged_entities
            if (used_context or (conv_state.active_topic and conv_state.active_topic in selected_topics))
            else turn_entities
        )

        # Only enforce exact-turn entity extraction for non-contextual queries
        eval_input = effective_query if used_context else question
        policy_eval = evaluate_policies(
            eval_input,
            retrieval.selected_documents,
            analysis,
            entities=eval_entities,
        )

        # Update isolated conversation memory with this turn's resolved topic & entities.
        new_topic = retrieval.selected_documents[0].topic if retrieval.selected_documents else conv_state.active_topic
        if not raw_analysis.injection_detected and not raw_analysis.out_of_scope_signal:
            self.memory.update(
                conversation_id=conversation_id,
                state=conv_state,
                new_entities=turn_entities,
                active_topic=new_topic if retrieval.selected_documents else None,
                primary_intent=intent_pred.primary_intent if intent_pred else None,
            )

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
            logger.info("Initializing EduAssist AI hybrid RAG engine...")
            app.state.engine = EduAssistEngine(active_settings)
            intent_ok = bool(
                app.state.engine.intent_classifier and app.state.engine.intent_classifier.available
            )
            logger.info(
                "Ready: %d docs | embeddings=%s | intent_classifier=%s | gemini_configured=%s",
                len(app.state.engine.documents),
                app.state.engine.index.backend_name,
                intent_ok,
                active_settings.gemini_configured,
            )
        yield

    app = FastAPI(
        title="EduAssist AI API",
        description="Domain-Specific Grounded RAG Parent Document Assistant",
        version="2.0.0",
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
            raise HTTPException(status_code=503, detail="Service is initializing.")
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
                conversation_id=request.conversation_id,
            )
        except Exception as exc:
            logger.exception("Chat processing failed: %s", exc)
            raise HTTPException(
                status_code=500,
                detail="Something went wrong. Please try again.",
            ) from exc

    return app


app = create_app()
