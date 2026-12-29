"""Cosine-similarity document retriever with version conflict resolution."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.document_loader import PolicyDocument
from app.embeddings import EmbeddingIndex
from app.policy_validator import QueryAnalysis
from app.schemas import RetrievedDocumentInfo


@dataclass
class RetrievalResult:
    selected_documents: list[PolicyDocument] = field(default_factory=list)
    score_map: dict[int, float] = field(default_factory=dict)
    audit_trail: list[RetrievedDocumentInfo] = field(default_factory=list)
    version_resolution_note: str | None = None
    is_relevant: bool = False


class PolicyRetriever:
    """Retrieves relevant policy documents using normalized cosine similarity."""

    def __init__(
        self,
        index: EmbeddingIndex,
        top_k: int = 3,
        relevance_threshold: float = 0.28,
    ) -> None:
        self.index = index
        self.top_k = top_k
        self.relevance_threshold = relevance_threshold

    def _effective_threshold(self) -> float:
        # Lexical fallback produces lower raw cosine scores on short Tamil/English queries.
        if self.index.backend_name == "lexical_fallback":
            return min(self.relevance_threshold, 0.14)
        return self.relevance_threshold

    def retrieve(self, question: str, analysis: QueryAnalysis) -> RetrievalResult:
        query_vec = self.index.encode_query(question)
        scores = (self.index.matrix @ query_vec).astype(np.float32)

        ranked_indices = np.argsort(-scores)
        score_map = {
            self.index.documents[i].document_id: float(scores[i])
            for i in range(len(self.index.documents))
        }
        top_score = float(scores[ranked_indices[0]]) if len(ranked_indices) else 0.0
        threshold = self._effective_threshold()

        # If prompt injection asks about pricing/plans, rescue the current fees topic
        # even when injection boilerplate dilutes the cosine score.
        if analysis.injection_detected and analysis.detected_topics:
            rescued = self._select_by_topics(
                analysis.detected_topics, analysis.historical_requested, score_map
            )
            if rescued:
                return self._build_result(
                    selected=rescued,
                    ranked_indices=ranked_indices,
                    score_map=score_map,
                    note="Prompt injection detected; resolved to latest applicable policy document(s).",
                    is_relevant=True,
                )

        # Avoid hallucinated retrieval for explicitly out-of-scope contact/office questions.
        if analysis.out_of_scope_signal:
            return self._build_result(
                selected=[],
                ranked_indices=ranked_indices,
                score_map=score_map,
                note="Query matched out-of-scope signal with no policy keywords.",
                is_relevant=False,
            )

        if top_score < threshold and not analysis.detected_topics:
            return self._build_result(
                selected=[],
                ranked_indices=ranked_indices,
                score_map=score_map,
                note=f"Top similarity score ({top_score:.3f}) below threshold ({threshold:.3f}).",
                is_relevant=False,
            )

        # Select top-K documents above threshold.
        # When explicit policy topic(s) were detected, keep retrieval focused on those
        # topics (plus any secondary doc with very high cosine similarity >= 0.55) so
        # unrelated low-scoring docs do not pollute answers or citations.
        candidates: list[PolicyDocument] = []
        if analysis.detected_topics:
            for idx in ranked_indices:
                doc = self.index.documents[idx]
                score = float(scores[idx])
                if doc.topic in analysis.detected_topics and score >= threshold * 0.55:
                    candidates.append(doc)
                elif score >= 0.55 and len(candidates) < self.top_k:
                    candidates.append(doc)
            # Ensure every detected topic is represented (handles short/Tamil paraphrases).
            for topic in analysis.detected_topics:
                if not any(d.topic == topic for d in candidates):
                    rescued = self._select_by_topics(
                        [topic], analysis.historical_requested, score_map
                    )
                    candidates.extend(rescued)
        else:
            for idx in ranked_indices:
                doc = self.index.documents[idx]
                if float(scores[idx]) >= threshold and len(candidates) < self.top_k:
                    candidates.append(doc)

        if not candidates:
            return self._build_result(
                selected=[],
                ranked_indices=ranked_indices,
                score_map=score_map,
                note=f"No documents passed relevance threshold ({threshold:.3f}).",
                is_relevant=False,
            )

        # Keep selection focused: if a non-historical top doc is clearly dominant and
        # another topic has a weak score, don't clutter generation context unnecessarily.
        selected, version_note = self._resolve_versions(
            candidates, analysis.historical_requested, score_map
        )

        # Limit to at most 2 distinct topics unless the query explicitly spans more.
        if len(selected) > 2 and not analysis.historical_requested:
            top_selected_score = max(score_map.get(d.document_id, 0.0) for d in selected)
            focused = [
                d
                for d in selected
                if score_map.get(d.document_id, 0.0) >= top_selected_score - 0.18
                or d.topic in analysis.detected_topics
            ]
            if focused:
                selected = focused[: self.top_k]

        return self._build_result(
            selected=selected,
            ranked_indices=ranked_indices,
            score_map=score_map,
            note=version_note,
            is_relevant=bool(selected),
        )

    def _select_by_topics(
        self,
        topics: list[str],
        historical: bool,
        score_map: dict[int, float],
    ) -> list[PolicyDocument]:
        selected: list[PolicyDocument] = []
        for topic in topics:
            matches = [d for d in self.index.documents if d.topic == topic]
            if not matches:
                continue
            if historical and any(d.is_superseded for d in matches):
                # Include historical version(s) first, plus latest for clarity.
                matches.sort(key=lambda d: d.effective_date or "", reverse=False)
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
        """Resolve version conflicts within the same topic using effective dates."""
        note: str | None = None
        all_by_topic: dict[str, list[PolicyDocument]] = {}
        for doc in self.index.documents:
            all_by_topic.setdefault(doc.topic, []).append(doc)

        resolved: list[PolicyDocument] = []
        seen_ids: set[int] = set()

        for doc in candidates:
            if historical_requested:
                # Explicitly asked for historical/old pricing: keep superseded doc and include latest if helpful.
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
        note: str | None,
        is_relevant: bool,
    ) -> RetrievalResult:
        selected_ids = {d.document_id for d in selected}
        audit: list[RetrievedDocumentInfo] = []
        for idx in ranked_indices:
            doc = self.index.documents[idx]
            is_sel = doc.document_id in selected_ids
            reason = None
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
            audit_trail=audit,
            version_resolution_note=note,
            is_relevant=is_relevant,
        )
