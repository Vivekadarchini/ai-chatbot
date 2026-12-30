"""
Hybrid document retriever combining:
  1. Multilingual dense embeddings (cosine similarity via NumPy)
  2. BM25 lexical retrieval (exact plan names, dates, numbers, bilingual terms)
  3. Fine-tuned intent classifier topic probabilities (soft boost, never exclusive)
  4. Metadata filtering & effective-date version conflict resolution
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from app.document_loader import PolicyDocument
from app.embeddings import EmbeddingIndex
from app.intent_classifier import IntentPrediction
from app.policy_validator import QueryAnalysis
from app.schemas import RetrievedDocumentInfo

# Small lexical bridge so BM25 also catches common Tamil/Tanglish terms accurately.
_LEXICAL_SYNONYMS: dict[str, str] = {
    "குடும்ப": "family children",
    "குடும்பத்": "family children",
    "குழந்தைகள்": "children child",
    "திட்ட": "plan",
    "திட்டத்தில்": "plan",
    "கட்டணம்": "fees cost month",
    "விலை": "price cost",
    "எக்ஸ்ப்ளோரர்": "explorer",
    "ஜனவரி": "january 2026",
    "பழைய": "january 2026",
    "பணம்": "refund payment",
    "திரும்ப": "refund",
    "ரத்து": "cancel renewal",
    "பாடங்கள்": "lessons",
    "வழிகாட்டி": "mentor session",
    "மெண்டர்": "mentor session",
    "ஆஃப்லைன்": "offline downloads",
    "பதிவிறக்க": "downloads offline",
    "சாதனம்": "devices android web browser",
    "kattanam": "fees cost month",
    "vilai": "price cost",
    "kudumba": "family children",
    "kudumbam": "family children",
    "kulandhai": "children child",
    "kolandhaigal": "children child",
    "thittam": "plan",
    "panam": "refund payment",
    "thirumba": "refund",
    "rattu": "cancel renewal",
    "paadam": "lessons",
    "paadangal": "lessons",
    "class": "lessons",
    "classes": "lessons",
    "naal": "days",
    "naatkal": "days",
    "mobile": "devices android",
    "phone": "devices android",
    "net": "offline internet",
    "wifi": "offline internet",
}


class SimpleBM25:
    """Lightweight pure-Python BM25 scorer over the indexed policy documents."""

    def __init__(self, documents: list[PolicyDocument], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_tokens = [self._tokenize(d.searchable_text) for d in documents]
        self.doc_lens = [len(toks) for toks in self.doc_tokens]
        self.avg_dl = sum(self.doc_lens) / max(len(self.doc_lens), 1)
        self.n_docs = len(documents)

        df: dict[str, int] = {}
        for toks in self.doc_tokens:
            for t in set(toks):
                df[t] = df.get(t, 0) + 1
        self.idf = {
            t: math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))
            for t, freq in df.items()
        }

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        lowered = text.lower()
        extras: list[str] = [lowered]
        for src, mapped in _LEXICAL_SYNONYMS.items():
            if src in lowered:
                extras.append(mapped)
        return re.findall(r"[a-z0-9₹]+", " ".join(extras))

    def scores(self, query: str) -> np.ndarray:
        q_tokens = self._tokenize(query)
        raw = np.zeros(self.n_docs, dtype=np.float32)
        if not q_tokens:
            return raw
        for i, d_toks in enumerate(self.doc_tokens):
            if not d_toks:
                continue
            tf_map: dict[str, int] = {}
            for t in d_toks:
                tf_map[t] = tf_map.get(t, 0) + 1
            dl = self.doc_lens[i]
            denom_norm = self.k1 * (1.0 - self.b + self.b * (dl / max(self.avg_dl, 1e-6)))
            total = 0.0
            for qt in q_tokens:
                tf = tf_map.get(qt, 0)
                if tf > 0:
                    total += self.idf.get(qt, 0.0) * (tf * (self.k1 + 1.0)) / (tf + denom_norm)
            raw[i] = total
        max_val = float(np.max(raw))
        if max_val > 0:
            raw = raw / max_val
        return raw


@dataclass
class RetrievalResult:
    selected_documents: list[PolicyDocument] = field(default_factory=list)
    score_map: dict[int, float] = field(default_factory=dict)
    dense_map: dict[int, float] = field(default_factory=dict)
    bm25_map: dict[int, float] = field(default_factory=dict)
    audit_trail: list[RetrievedDocumentInfo] = field(default_factory=list)
    version_resolution_note: str | None = None
    is_relevant: bool = False


class PolicyRetriever:
    """Hybrid dense + BM25 + intent-reranked retriever with version resolution."""

    def __init__(
        self,
        index: EmbeddingIndex,
        top_k: int = 3,
        relevance_threshold: float = 0.28,
    ) -> None:
        self.index = index
        self.top_k = top_k
        self.relevance_threshold = relevance_threshold
        self.bm25 = SimpleBM25(index.documents)

    def _effective_threshold(self) -> float:
        if self.index.backend_name == "lexical_fallback":
            return min(self.relevance_threshold, 0.14)
        return self.relevance_threshold

    def retrieve(
        self,
        question: str,
        analysis: QueryAnalysis,
        intent_pred: IntentPrediction | None = None,
    ) -> RetrievalResult:
        query_vec = self.index.encode_query(question)
        dense_scores = (self.index.matrix @ query_vec).astype(np.float32)
        bm25_scores = self.bm25.scores(question)

        # Hybrid score fusion: dense multilingual meaning (0.55) + BM25 exact terms (0.25)
        # + fine-tuned intent classifier topic probability (0.20, when available).
        intent_scores = np.zeros(len(self.index.documents), dtype=np.float32)
        has_intent = bool(intent_pred and intent_pred.available)
        if has_intent and intent_pred is not None:
            for i, doc in enumerate(self.index.documents):
                intent_scores[i] = float(intent_pred.topic_scores.get(doc.topic, 0.0))

        if has_intent:
            hybrid_scores = 0.55 * np.maximum(dense_scores, 0.0) + 0.25 * bm25_scores + 0.20 * intent_scores
        else:
            hybrid_scores = 0.72 * np.maximum(dense_scores, 0.0) + 0.28 * bm25_scores

        ranked_indices = np.argsort(-hybrid_scores)
        score_map = {
            self.index.documents[i].document_id: float(hybrid_scores[i])
            for i in range(len(self.index.documents))
        }
        dense_map = {
            self.index.documents[i].document_id: float(dense_scores[i])
            for i in range(len(self.index.documents))
        }
        bm25_map = {
            self.index.documents[i].document_id: float(bm25_scores[i])
            for i in range(len(self.index.documents))
        }

        top_dense = float(np.max(dense_scores)) if len(dense_scores) else 0.0
        threshold = self._effective_threshold()

        # Combine rule-based topics and high-confidence classifier-predicted topics
        # (never relying solely on predicted intent).
        combined_topics = list(analysis.detected_topics)
        if has_intent and intent_pred is not None:
            for topic, prob in sorted(intent_pred.topic_scores.items(), key=lambda x: -x[1]):
                if prob >= 0.45 and topic not in combined_topics:
                    combined_topics.append(topic)

        # Prompt injection rescue: ignore override phrasing and fetch underlying policy doc(s).
        if analysis.injection_detected and combined_topics:
            rescued = self._select_by_topics(combined_topics, analysis.historical_requested)
            if rescued:
                return self._build_result(
                    selected=rescued,
                    ranked_indices=ranked_indices,
                    score_map=score_map,
                    dense_map=dense_map,
                    bm25_map=bm25_map,
                    note="Prompt injection detected; resolved to latest applicable policy document(s).",
                    is_relevant=True,
                )

        # Refuse explicitly out-of-scope / unknown queries with zero policy signals.
        intent_oos = bool(has_intent and intent_pred is not None and intent_pred.is_out_of_scope)
        if (analysis.out_of_scope_signal and not analysis.detected_topics) or (
            intent_oos and not analysis.detected_topics and top_dense < 0.42
        ):
            return self._build_result(
                selected=[],
                ranked_indices=ranked_indices,
                score_map=score_map,
                dense_map=dense_map,
                bm25_map=bm25_map,
                note="Query classified as out-of-scope or unknown with no matching policy evidence.",
                is_relevant=False,
            )

        if top_dense < threshold and not combined_topics:
            return self._build_result(
                selected=[],
                ranked_indices=ranked_indices,
                score_map=score_map,
                dense_map=dense_map,
                bm25_map=bm25_map,
                note=f"Top dense similarity ({top_dense:.3f}) below threshold ({threshold:.3f}).",
                is_relevant=False,
            )

        candidates: list[PolicyDocument] = []
        if combined_topics:
            for idx in ranked_indices:
                doc = self.index.documents[idx]
                d_score = float(dense_scores[idx])
                h_score = float(hybrid_scores[idx])
                if doc.topic in combined_topics and (d_score >= threshold * 0.50 or h_score >= 0.25):
                    candidates.append(doc)
                elif d_score >= 0.55 and len(candidates) < self.top_k:
                    candidates.append(doc)
            # Ensure every high-confidence detected topic has its active document represented.
            for topic in analysis.detected_topics:
                if not any(d.topic == topic for d in candidates):
                    candidates.extend(
                        self._select_by_topics([topic], analysis.historical_requested)
                    )
        else:
            for idx in ranked_indices:
                doc = self.index.documents[idx]
                if float(dense_scores[idx]) >= threshold and len(candidates) < self.top_k:
                    candidates.append(doc)

        if not candidates:
            return self._build_result(
                selected=[],
                ranked_indices=ranked_indices,
                score_map=score_map,
                dense_map=dense_map,
                bm25_map=bm25_map,
                note=f"No documents passed hybrid relevance threshold ({threshold:.3f}).",
                is_relevant=False,
            )

        selected, version_note = self._resolve_versions(
            candidates, analysis.historical_requested, score_map
        )

        # Allow multi-document answers for genuinely multi-part queries while trimming weak ties.
        if len(selected) > 2 and not analysis.historical_requested:
            top_sel = max(score_map.get(d.document_id, 0.0) for d in selected)
            focused = [
                d
                for d in selected
                if score_map.get(d.document_id, 0.0) >= top_sel - 0.18
                or d.topic in analysis.detected_topics
            ]
            if focused:
                selected = focused[: self.top_k]

        return self._build_result(
            selected=selected,
            ranked_indices=ranked_indices,
            score_map=score_map,
            dense_map=dense_map,
            bm25_map=bm25_map,
            note=version_note,
            is_relevant=bool(selected),
        )

    def _select_by_topics(
        self,
        topics: list[str],
        historical: bool,
    ) -> list[PolicyDocument]:
        selected: list[PolicyDocument] = []
        for topic in topics:
            matches = [d for d in self.index.documents if d.topic == topic]
            if not matches:
                continue
            if historical and any(d.is_superseded for d in matches):
                matches.sort(key=lambda d: d.effective_date or "")
                selected.extend(matches)
            else:
                active = [d for d in matches if not d.is_superseded] or matches
                active.sort(key=lambda d: d.effective_date or "", reverse=True)
                selected.append(active[0])
        return selected

    def _resolve_versions(
        self,
        candidates: list[PolicyDocument],
        historical_requested: bool,
        score_map: dict[int, float],
    ) -> tuple[list[PolicyDocument], str | None]:
        note: str | None = None
        all_by_topic: dict[str, list[PolicyDocument]] = {}
        for doc in self.index.documents:
            all_by_topic.setdefault(doc.topic, []).append(doc)

        resolved: list[PolicyDocument] = []
        seen_ids: set[int] = set()

        for doc in candidates:
            if historical_requested:
                if doc.document_id not in seen_ids:
                    resolved.append(doc)
                    seen_ids.add(doc.document_id)
                if doc.topic == "fees":
                    for peer in sorted(all_by_topic.get("fees", []), key=lambda d: d.effective_date or ""):
                        if peer.document_id not in seen_ids:
                            resolved.append(peer)
                            seen_ids.add(peer.document_id)
                    note = "Historical pricing requested; retained both January 2026 and November 2026 fee records."
                continue

            if doc.is_superseded and doc.superseded_by is not None:
                latest = next(
                    (d for d in self.index.documents if d.document_id == doc.superseded_by),
                    None,
                )
                if latest:
                    note = (
                        f"Version resolution: '{doc.title}' ({doc.effective_date}) was superseded "
                        f"by '{latest.title}' ({latest.effective_date})."
                    )
                    if latest.document_id not in seen_ids:
                        resolved.append(latest)
                        seen_ids.add(latest.document_id)
                continue

            if doc.document_id not in seen_ids:
                resolved.append(doc)
                seen_ids.add(doc.document_id)

        resolved.sort(
            key=lambda d: (
                d.effective_date or "" if historical_requested else "",
                -score_map.get(d.document_id, 0.0),
            )
        )
        return resolved, note

    def _build_result(
        self,
        selected: list[PolicyDocument],
        ranked_indices: np.ndarray,
        score_map: dict[int, float],
        dense_map: dict[int, float],
        bm25_map: dict[int, float],
        note: str | None,
        is_relevant: bool,
    ) -> RetrievalResult:
        selected_ids = {d.document_id for d in selected}
        audit: list[RetrievedDocumentInfo] = []
        for idx in ranked_indices:
            doc = self.index.documents[idx]
            is_sel = doc.document_id in selected_ids
            if is_sel:
                reason = "Selected as relevant evidence"
            elif doc.is_superseded and any(s.topic == doc.topic for s in selected):
                reason = f"Superseded by document #{doc.superseded_by}"
            elif not is_relevant:
                reason = "Below relevance threshold or out of scope"
            else:
                reason = "Not selected for generation context"

            audit.append(
                RetrievedDocumentInfo(
                    document_id=doc.document_id,
                    title=doc.title,
                    filename=doc.filename,
                    topic=doc.topic,
                    effective_date=doc.effective_date,
                    score=round(score_map.get(doc.document_id, 0.0), 4),
                    selected=is_sel,
                    is_superseded=doc.is_superseded,
                    reason=reason,
                )
            )
        return RetrievalResult(
            selected_documents=selected,
            score_map=score_map,
            dense_map=dense_map,
            bm25_map=bm25_map,
            audit_trail=audit,
            version_resolution_note=note,
            is_relevant=is_relevant,
        )
