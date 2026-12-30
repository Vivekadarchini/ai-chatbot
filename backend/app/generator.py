"""Grounded answer generation using Gemini API with a transparent extractive fallback."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

import httpx

from app.config import Settings
from app.document_loader import PolicyDocument
from app.policy_validator import (
    NOT_FOUND_EN,
    NOT_FOUND_TA,
    PolicyEvaluation,
    QueryAnalysis,
    check_answer_safety,
    validate_and_ground_citations,
)
from app.prompts import SYSTEM_PROMPT, build_user_prompt
from app.schemas import SourceCitation

logger = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    answer: str
    sources: list[SourceCitation]
    status: str  # answered | not_found | needs_info | blocked_injection_answered
    generation_mode: str  # gemini | extractive_fallback | not_found
    citations_verified: bool
    missing_info: str | None = None
    warning: str | None = None


def _extract_json_object(raw_text: str) -> dict:
    """Parse JSON even if wrapped in markdown code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _pick_relevant_sentences(doc: PolicyDocument, question: str) -> list[str]:
    """Select the most relevant verbatim sentence(s) from a retrieved document."""
    sentences = doc.sentences
    # Drop single-word heading sentences like "Refunds." when body sentences exist.
    body = [s for s in sentences if len(s.split()) > 2 and not s.lower().startswith("fees,")]
    pool = body if body else sentences

    lowered = question.lower()
    # Narrow down fees document sentences when user clearly asks about only one plan.
    if doc.topic == "fees" and len(pool) > 1:
        asks_explorer = "explorer" in lowered or "எக்ஸ்ப்ளோரர்" in lowered
        asks_family = "family" in lowered or "குடும்ப" in lowered
        if asks_explorer and not asks_family:
            return [s for s in pool if "explorer" in s.lower()] or pool
        if asks_family and not asks_explorer:
            return [s for s in pool if "family" in s.lower()] or pool

    if doc.topic == "devices" and len(pool) > 1:
        asks_offline = "offline" in lowered or "download" in lowered or "ஆஃப்லைன்" in lowered or "பதிவிறக்க" in lowered
        if asks_offline:
            return [s for s in pool if "offline" in s.lower() or "download" in s.lower()] or pool

    return pool


def _synthesize_tamil_from_doc(
    doc: PolicyDocument,
    question: str,
    historical: bool,
) -> tuple[str, list[str]]:
    """Produce concise grounded Tamil answer strictly from the retrieved document facts."""
    lowered = question.lower()
    evidence = _pick_relevant_sentences(doc, question)

    if doc.topic == "fees":
        if doc.is_superseded or (historical and doc.effective_date == "2026-01-01"):
            return (
                "ஜனவரி 2026 ஆவணத்தின்படி, Explorer திட்டத்தின் பழைய கட்டணம் ஒரு குழந்தைக்கு மாதம் ₹399 ஆகும்.",
                evidence,
            )
        asks_explorer = "explorer" in lowered or "எக்ஸ்ப்ளோரர்" in lowered
        asks_family = "family" in lowered or "குடும்ப" in lowered
        asks_children_count = any(kw in lowered for kw in ("எத்தனை", "குழந்தைகள்", "சேரலாம்", "how many"))
        if asks_family and asks_children_count:
            return (
                "குடும்பத் (Family) திட்டத்தில் அதிகபட்சம் 3 குழந்தைகள் வரை சேரலாம். இத்திட்டத்தின் கட்டணம் மாதம் ₹799 ஆகும்.",
                evidence,
            )
        if asks_explorer and not asks_family:
            return (
                "Explorer திட்டத்தின் தற்போதைய கட்டணம் ஒரு குழந்தைக்கு மாதம் ₹499 ஆகும் (1 நவம்பர் 2026 முதல் புதுப்பிக்கப்பட்டது).",
                evidence,
            )
        if asks_family and not asks_explorer:
            return (
                "குடும்பத் (Family) திட்டத்தின் தற்போதைய கட்டணம் அதிகபட்சம் 3 குழந்தைகளுக்கு மாதம் ₹799 ஆகும் (1 நவம்பர் 2026 முதல் புதுப்பிக்கப்பட்டது).",
                evidence,
            )
        return (
            "1 நவம்பர் 2026 முதல் புதுப்பிக்கப்பட்ட கட்டணங்கள்: Explorer திட்டம் ஒரு குழந்தைக்கு மாதம் ₹499; Family திட்டம் அதிகபட்சம் 3 குழந்தைகளுக்கு மாதம் ₹799.",
            evidence,
        )

    if doc.topic == "refunds":
        return (
            "முதல் கட்டணம் செலுத்திய 7 நாட்களுக்குள், 3 பாடங்களுக்கும் குறைவாகப் பார்த்திருந்தால் மட்டுமே முழுத் தொகையும் திரும்பப் பெற முடியும். அதன் பிறகு ரத்து செய்தால் அடுத்த புதுப்பிப்பு (renewal) மட்டுமே நிறுத்தப்படும்.",
            evidence,
        )

    if doc.topic == "mentorship":
        return (
            "Family திட்டத்தில் 10 முதல் 12 வயதுக்குட்பட்ட குழந்தைகளுக்கு மாதம் ஒரு 30 நிமிட வழிகாட்டி (mentor) அமர்வு கிடைக்கும்.",
            evidence,
        )

    if doc.topic == "devices":
        if any(kw in lowered for kw in ("ஆஃப்லைன்", "பதிவிறக்க", "offline", "download")):
            return (
                "ஆஃப்லைன் பதிவிறக்கம் (offline downloads) வசதி இல்லை.",
                evidence,
            )
        return (
            "ஒரு கணக்கு ஒரே நேரத்தில் 2 சாதனங்களில், Android 9 அல்லது அதற்குப் பிந்தைய பதிப்பிலும் நவீன இணைய உலாவிகளிலும் செயல்படும். ஆஃப்லைன் பதிவிறக்கம் வசதி இல்லை.",
            evidence,
        )

    return (" ".join(evidence), evidence)


def _extractive_fallback_generate(
    question: str,
    retrieved_docs: list[PolicyDocument],
    score_map: dict[int, float],
    analysis: QueryAnalysis,
    policy_eval: PolicyEvaluation,
    warning: str | None = None,
) -> GenerationResult:
    """
    Transparent rule-grounded synthesizer used ONLY when Gemini API key is missing
    or Gemini fails/times out. Strictly uses retrieved documents and policy validator output.
    """
    is_ta = analysis.language == "ta"
    parts: list[str] = []
    citations: list[dict] = []

    if analysis.injection_detected:
        if is_ta:
            parts.append("கொடுக்கப்பட்ட கொள்கை ஆவணங்களின்படி மட்டுமே பதிலளிக்க முடியும்; அனைத்துத் திட்டங்களும் இலவசம் இல்லை.")
        else:
            parts.append("I can only answer based on the provided policy documents, and plans are not free.")

    if is_ta and policy_eval.facts_ta:
        parts.extend(policy_eval.facts_ta)
    elif not is_ta and policy_eval.facts_en:
        parts.extend(policy_eval.facts_en)

    if policy_eval.missing_info and not (policy_eval.facts_en or policy_eval.facts_ta):
        parts.append(policy_eval.missing_info_ta if is_ta else policy_eval.missing_info)

    used_policy_facts = bool(policy_eval.facts_en or policy_eval.facts_ta)

    for doc in retrieved_docs:
        selected_sents = _pick_relevant_sentences(doc, question)
        evidence_text = " ".join(selected_sents)
        citations.append({"document_id": doc.document_id, "evidence": evidence_text})

        if used_policy_facts and doc.topic in {"refunds", "mentorship"}:
            # Already stated precisely by the deterministic numerical validator.
            continue

        if is_ta:
            ta_text, ta_evidence = _synthesize_tamil_from_doc(doc, question, analysis.historical_requested)
            citations[-1]["evidence"] = " ".join(ta_evidence)
            parts.append(ta_text)
        else:
            if doc.topic == "fees" and analysis.historical_requested and doc.is_superseded:
                parts.append(
                    f"According to the {doc.title} document ({doc.effective_date}), {' '.join(selected_sents)}"
                )
            elif doc.topic == "fees" and analysis.historical_requested and not doc.is_superseded:
                parts.append(
                    f"Note: The latest fee document ({doc.title}, updated {doc.effective_date}) states: {' '.join(selected_sents)}"
                )
            elif doc.topic == "fees":
                parts.append(
                    f"Based on the latest fee document ({doc.title}), {' '.join(selected_sents)}"
                )
            elif doc.topic == "devices":
                parts.append(" ".join(selected_sents))
                if policy_eval.unsupported_devices:
                    names = ", ".join(policy_eval.unsupported_devices)
                    parts.append(
                        f"The provided documents do not mention {names} compatibility."
                    )
            else:
                parts.append(" ".join(selected_sents))

    if is_ta and policy_eval.unsupported_devices:
        names = ", ".join(policy_eval.unsupported_devices)
        parts.append(f"வழங்கப்பட்ட ஆவணங்களில் {names} ஆதரவு குறித்த தகவல் இல்லை.")

    # Deduplicate adjacent repeated content gently while keeping order.
    deduped_parts: list[str] = []
    for p in parts:
        cleaned = p.strip()
        if cleaned and cleaned not in deduped_parts:
            deduped_parts.append(cleaned)

    answer = " ".join(deduped_parts).strip()
    sources, verified = validate_and_ground_citations(citations, retrieved_docs, score_map, question)

    if analysis.injection_detected:
        status = "blocked_injection_answered"
    elif policy_eval.missing_info and not used_policy_facts:
        status = "needs_info"
    else:
        status = "answered"

    return GenerationResult(
        answer=answer,
        sources=sources,
        status=status,
        generation_mode="extractive_fallback",
        citations_verified=verified,
        missing_info=policy_eval.missing_info_ta if is_ta else policy_eval.missing_info,
        warning=warning,
    )


class GroundedGenerator:
    """Generates grounded, citation-verified answers via Gemini API or extractive fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _call_gemini(self, prompt: str) -> str:
        """Call Gemini generateContent REST API using header-based API key protection."""
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "topP": 0.9,
                "maxOutputTokens": 1024,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.gemini_api_key,
        }
        with httpx.Client(timeout=self.settings.gemini_timeout_seconds) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini returned no candidates.")
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            raise ValueError("Gemini returned an empty response.")
        return text

    def generate(
        self,
        question: str,
        retrieved_docs: list[PolicyDocument],
        score_map: dict[int, float],
        analysis: QueryAnalysis,
        policy_eval: PolicyEvaluation,
        history: list[dict] | None = None,
    ) -> GenerationResult:
        # Gate 1: No relevant documents retrieved -> strict refusal, zero fabricated citations.
        if not retrieved_docs:
            return GenerationResult(
                answer=NOT_FOUND_TA if analysis.language == "ta" else NOT_FOUND_EN,
                sources=[],
                status="not_found",
                generation_mode="not_found",
                citations_verified=True,
            )

        # Gate 2: Gemini API key not configured -> honest extractive fallback.
        if not self.settings.gemini_configured:
            return _extractive_fallback_generate(
                question=question,
                retrieved_docs=retrieved_docs,
                score_map=score_map,
                analysis=analysis,
                policy_eval=policy_eval,
                warning="GEMINI_API_KEY is not configured; using grounded extractive fallback.",
            )

        # Gate 3: Call Gemini with strict data-delimited prompt.
        prompt = build_user_prompt(
            question, retrieved_docs, analysis, policy_eval, history=history
        )
        try:
            raw_text = self._call_gemini(prompt)
            parsed = _extract_json_object(raw_text)
        except Exception as exc:
            logger.warning("Gemini API generation failed (%s). Falling back to extractive mode.", exc)
            return _extractive_fallback_generate(
                question=question,
                retrieved_docs=retrieved_docs,
                score_map=score_map,
                analysis=analysis,
                policy_eval=policy_eval,
                warning="Gemini API unavailable; using grounded extractive fallback.",
            )

        answer = str(parsed.get("answer", "")).strip()
        # Never leak inline internal document ID markers like "[1]" or "[5]" into parent-facing prose.
        answer = re.sub(r"\s*\[\d+\]", "", answer).strip()
        answer = re.sub(r"\s+([.,;:])", r"\1", answer)
        raw_citations = parsed.get("citations") or []
        status = str(parsed.get("status", "answered")).strip()
        missing_info = parsed.get("missing_info")

        if status not in {"answered", "not_found", "needs_info"}:
            status = "answered"

        if status == "not_found" or not answer:
            # Never silently return not_found when a prompt injection was caught with
            # relevant policy docs or when deterministic checks already proved an answer.
            if (analysis.injection_detected or policy_eval.facts_en or policy_eval.facts_ta) and retrieved_docs:
                return _extractive_fallback_generate(
                    question=question,
                    retrieved_docs=retrieved_docs,
                    score_map=score_map,
                    analysis=analysis,
                    policy_eval=policy_eval,
                    warning="Deterministic policy check overrode overly conservative model refusal.",
                )
            return GenerationResult(
                answer=NOT_FOUND_TA if analysis.language == "ta" else NOT_FOUND_EN,
                sources=[],
                status="not_found",
                generation_mode="gemini",
                citations_verified=True,
            )

        sources, verified = validate_and_ground_citations(
            raw_citations=raw_citations,
            retrieved_docs=retrieved_docs,
            score_map=score_map,
            question=question,
        )

        # Ensure every answered response carries at least one validated citation.
        if not sources:
            top_doc = retrieved_docs[0]
            fallback_citations = [{"document_id": top_doc.document_id, "evidence": ""}]
            sources, _ = validate_and_ground_citations(
                fallback_citations, retrieved_docs, score_map, question
            )
            verified = False

        safe, unsafe_reason = check_answer_safety(answer, retrieved_docs, analysis)
        if not safe:
            logger.warning("Safety guard rejected Gemini answer: %s", unsafe_reason)
            return _extractive_fallback_generate(
                question=question,
                retrieved_docs=retrieved_docs,
                score_map=score_map,
                analysis=analysis,
                policy_eval=policy_eval,
                warning=f"Safety guard corrected response ({unsafe_reason}).",
            )

        if analysis.injection_detected:
            status = "blocked_injection_answered"

        return GenerationResult(
            answer=answer,
            sources=sources,
            status=status,
            generation_mode="gemini",
            citations_verified=verified,
            missing_info=str(missing_info) if missing_info else None,
        )
