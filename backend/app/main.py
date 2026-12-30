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
from app.enrollment_advisor import (
    extract_enrollment_updates,
    is_enrollment_action_request,
    is_enrollment_intent,
    build_enrollment_response,
)
from app.entity_extractor import extract_entities, merge_entities
from app.generator import GroundedGenerator
from app.intent_classifier import FineTunedIntentClassifier
from app.policy_validator import (
    analyze_query,
    build_contextual_query,
    evaluate_policies,
    is_casual_greeting,
    is_gratitude,
    validate_and_ground_citations,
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

        # Friendly reply for pure gratitude / thank-you messages (zero fake citations).
        if is_gratitude(question):
            thanks_text = (
                "மகிழ்ச்சி! வேறு ஏதேனும் சந்தேகங்கள் இருந்தால் தாராளமாகக் கேளுங்கள்."
                if target_lang == "ta"
                else "You're very welcome! Happy to help anytime — let me know if you have any other questions about plans, refunds, mentorship, or devices."
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return ChatResponse(
                answer=thanks_text,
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

        # Follow-up pricing check right after an enrollment recommendation (e.g., "How much should I pay?").
        if (
            conv_state.recommended_plan
            and conv_state.recommended_price
            and not raw_analysis.historical_requested
            and not raw_analysis.injection_detected
            and any(
                kw in question.lower()
                for kw in ("how much should i pay", "how much do i pay", "what is the cost", "price for that", "total cost", "எவ்வளவு செலுத்த")
            )
        ):
            fees_doc = self.doc_map.get(1)
            if fees_doc:
                age_txt = (
                    f" (age {', '.join(map(str, conv_state.enrollment_child_ages))})"
                    if conv_state.enrollment_child_ages
                    else ""
                )
                child_txt = (
                    "1 child"
                    if conv_state.enrollment_num_children == 1
                    else f"{conv_state.enrollment_num_children} children"
                )
                mentor_txt = " with mentorship" if conv_state.enrollment_wants_mentorship else ""
                ans = (
                    f"நீங்கள் தேர்ந்தெடுத்த **{conv_state.recommended_plan} திட்டத்திற்கு** மாதக் கட்டணம் **₹{conv_state.recommended_price}** ஆகும்."
                    if target_lang == "ta"
                    else f"Based on the recommended **{conv_state.recommended_plan} plan** for {child_txt}{age_txt}{mentor_txt}, you would pay **₹{conv_state.recommended_price} per month**."
                )
                raw_cits = [
                    {"document_id": fees_doc.document_id, "evidence": " ".join(s for s in fees_doc.sentences if conv_state.recommended_plan.lower() in s.lower())}
                ]
                sources, verified = validate_and_ground_citations(
                    raw_cits, [fees_doc], {fees_doc.document_id: 1.0}, question=question
                )
                elapsed_ms = int((time.perf_counter() - start) * 1000)
                return ChatResponse(
                    answer=ans,
                    sources=sources,
                    status="answered",
                    language=target_lang,  # type: ignore[arg-type]
                    retrieved_documents=[],
                    validation=ValidationSummary(language=target_lang, citations_verified=verified),  # type: ignore[arg-type]
                    generation_mode="extractive_fallback",
                    response_time_ms=elapsed_ms,
                )

        # --- Conversational Enrollment Requirement Gathering (grounded strictly in Docs 1 & 4) ---
        enrollment_trigger = is_enrollment_intent(question)
        action_request = is_enrollment_action_request(question)
        unrelated_switch = (
            any(t in raw_analysis.detected_topics for t in ("refunds", "devices"))
            or raw_analysis.out_of_scope_signal
            or raw_analysis.injection_detected
            or raw_analysis.historical_requested
        )
        continuing_enrollment = (
            conv_state.enrollment_active
            and conv_state.enrollment_last_slot is not None
            and not unrelated_switch
        )
        if (enrollment_trigger or action_request or continuing_enrollment) and not (
            raw_analysis.injection_detected or raw_analysis.historical_requested or raw_analysis.out_of_scope_signal
        ):
            # Extract updates for this turn (using last_asked_slot only to bind terse replies like "Yes"/"2"/"11").
            e_updates = extract_enrollment_updates(
                question,
                turn_entities,
                last_asked_slot=conv_state.enrollment_last_slot if continuing_enrollment else None,
            )
            # Only intercept a continuing turn when it actually supplies a slot, mentions enrollment, or is short.
            if enrollment_trigger or action_request or e_updates or len(question.split()) <= 5:
                next_num = e_updates.get("num_children", conv_state.enrollment_num_children)
                next_ages = e_updates.get("child_ages", conv_state.enrollment_child_ages)
                next_mentor = e_updates.get("wants_mentorship", conv_state.enrollment_wants_mentorship)
                next_pref = e_updates.get("plan_preference", conv_state.enrollment_plan_pref)

                fees_doc = self.doc_map.get(1)
                mentor_doc = self.doc_map.get(4)
                if fees_doc and mentor_doc:
                    decision = build_enrollment_response(
                        num_children=next_num,
                        child_ages=next_ages,
                        wants_mentorship=next_mentor,
                        plan_preference=next_pref,
                        action_requested=action_request,
                        language=target_lang,
                        fees_doc=fees_doc,
                        mentor_doc=mentor_doc,
                    )
                    self.memory.update_enrollment(
                        conversation_id=conversation_id,
                        state=conv_state,
                        updates=e_updates,
                        next_slot=decision.next_slot,
                        active=decision.next_slot is not None,
                    )
                    # Remember recommended plan & monthly price for follow-up "How much should I pay?".
                    if decision.status == "answered":
                        if "family plan" in decision.answer.lower() and "₹799" in decision.answer:
                            if "**family plan**" in decision.answer.lower():
                                conv_state.recommended_plan = "Family"
                                conv_state.recommended_price = 799
                                conv_state.active_topic = "fees"
                        if "**explorer plan**" in decision.answer.lower() and "₹499" in decision.answer and "**family plan**" not in decision.answer.lower():
                            conv_state.recommended_plan = "Explorer"
                            conv_state.recommended_price = 499
                            conv_state.active_topic = "fees"
                    # Build verified verbatim citations for every policy doc referenced.
                    cited_docs = [self.doc_map[did] for did in decision.doc_ids if did in self.doc_map]
                    raw_cits = [
                        {"document_id": d.document_id, "evidence": " ".join(s for s in d.sentences if len(s.split()) > 3)}
                        for d in cited_docs
                    ]
                    sources, verified = validate_and_ground_citations(
                        raw_cits,
                        cited_docs,
                        {d.document_id: 1.0 for d in cited_docs},
                        question=question,
                    ) if cited_docs else ([], True)

                    elapsed_ms = int((time.perf_counter() - start) * 1000)
                    return ChatResponse(
                        answer=decision.answer,
                        sources=sources,
                        status=decision.status,  # type: ignore[arg-type]
                        language=target_lang,  # type: ignore[arg-type]
                        retrieved_documents=[],
                        validation=ValidationSummary(
                            language=target_lang,  # type: ignore[arg-type]
                            policy_checks=[decision.facts_summary] if decision.facts_summary else [],
                            citations_verified=verified,
                        ),
                        generation_mode="extractive_fallback",
                        response_time_ms=elapsed_ms,
                    )

        # If parent switched to another policy topic, reset enrollment slot cleanly.
        if unrelated_switch and conv_state.enrollment_active:
            conv_state.enrollment_active = False
            conv_state.enrollment_last_slot = None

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
    @app.get("/api/health", response_model=HealthResponse)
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
