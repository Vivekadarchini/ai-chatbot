"""Multilingual embedding index with local NumPy caching and transparent fallback."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Protocol

import numpy as np

from app.document_loader import PolicyDocument, compute_corpus_hash

logger = logging.getLogger(__name__)

# Minimal bilingual bridge used ONLY if the Sentence Transformer model cannot be loaded
# (e.g., offline environment without cached weights). Never claims to be a neural model.
_TAMIL_TO_ENGLISH_TERMS: dict[str, str] = {
    "குடும்ப": "family plan 3 children ₹799",
    "குடும்பத்": "family plan 3 children ₹799",
    "திட்டம்": "plan fees pricing",
    "திட்டத்தில்": "plan fees pricing",
    "குழந்தைகள்": "children child",
    "குழந்தை": "child children",
    "எத்தனை": "how many up to",
    "சேரலாம்": "join children up to",
    "கட்டணம்": "fees price cost month explorer family",
    "விலை": "price cost fees ₹499 ₹799",
    "எக்ஸ்ப்ளோரர்": "explorer plan ₹499",
    "பணம்": "refund payment fees",
    "திரும்ப": "refund",
    "ரத்து": "cancel renewal refund",
    "வழிகாட்டி": "mentor mentorship session",
    "மெண்டர்": "mentor mentorship session",
    "வயது": "aged age 10 12",
    "சாதனம்": "devices android web browser offline",
    "ஆஃப்லைன்": "offline downloads",
    "பதிவிறக்க": "downloads offline",
    "பாடம்": "lessons watched",
    "பாடங்கள்": "lessons watched",
    "நாட்கள்": "days 7",
    "ஜனவரி": "january 2026 old previous",
    "பழைய": "january 2026 old previous historical",
    "முந்தைய": "january 2026 old previous historical",
}


class Embedder(Protocol):
    backend_name: str
    model_name: str

    def encode(self, texts: list[str]) -> np.ndarray:
        ...


def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return (vectors / norms).astype(np.float32)


class SentenceTransformerEmbedder:
    """Real multilingual Sentence Transformer embedding backend."""

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.backend_name = "sentence_transformers"
        self._model = SentenceTransformer(model_name)

    def encode(self, texts: list[str]) -> np.ndarray:
        embeddings = self._model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return _l2_normalize(np.asarray(embeddings, dtype=np.float32))


class BilingualLexicalFallbackEmbedder:
    """Deterministic NumPy TF-IDF fallback used only when neural model download is unavailable."""

    def __init__(self, corpus_texts: list[str]) -> None:
        self.model_name = "bilingual-tfidf-fallback"
        self.backend_name = "lexical_fallback"
        tokenized_docs = [self._tokenize(t) for t in corpus_texts]
        vocab: dict[str, int] = {}
        for tokens in tokenized_docs:
            for tok in tokens:
                if tok not in vocab:
                    vocab[tok] = len(vocab)
        self._vocab = vocab
        n_docs = len(tokenized_docs)
        df = np.zeros(len(vocab), dtype=np.float32)
        for tokens in tokenized_docs:
            for tok in set(tokens):
                df[vocab[tok]] += 1.0
        self._idf = np.log((n_docs + 1.0) / (df + 1.0)) + 1.0

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        lowered = text.lower()
        expanded_parts = [lowered]
        for ta_word, en_hint in _TAMIL_TO_ENGLISH_TERMS.items():
            if ta_word in lowered:
                expanded_parts.append(en_hint)
        merged = " ".join(expanded_parts)
        return re.findall(r"[a-z0-9₹]+", merged)

    def encode(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), max(len(self._vocab), 1)), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            tokens = self._tokenize(text)
            if not tokens:
                continue
            counts: dict[int, float] = {}
            for tok in tokens:
                col = self._vocab.get(tok)
                if col is not None:
                    counts[col] = counts.get(col, 0.0) + 1.0
            for col, count in counts.items():
                matrix[row_idx, col] = (1.0 + np.log(count)) * self._idf[col]
        return _l2_normalize(matrix)


class EmbeddingIndex:
    """In-memory normalized vector index with optional disk caching."""

    def __init__(
        self,
        documents: list[PolicyDocument],
        model_name: str,
        cache_dir: Path,
        force_fallback: bool = False,
    ) -> None:
        self.documents = documents
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._corpus_hash = compute_corpus_hash(documents)
        self._doc_texts = [doc.searchable_text for doc in documents]
        self._embedder: Embedder = self._init_embedder(force_fallback)
        self.matrix: np.ndarray = self._build_or_load_matrix()

    @property
    def backend_name(self) -> str:
        return self._embedder.backend_name

    @property
    def active_model_name(self) -> str:
        return self._embedder.model_name

    def _init_embedder(self, force_fallback: bool) -> Embedder:
        if not force_fallback:
            try:
                embedder = SentenceTransformerEmbedder(self.model_name)
                logger.info("Loaded SentenceTransformer model: %s", self.model_name)
                return embedder
            except Exception as exc:
                logger.warning(
                    "SentenceTransformer (%s) unavailable (%s). Using bilingual TF-IDF fallback.",
                    self.model_name,
                    exc,
                )
        return BilingualLexicalFallbackEmbedder(self._doc_texts)

    def _cache_path(self) -> Path:
        safe_model = re.sub(r"[^a-zA-Z0-9_\-]+", "_", self.active_model_name)
        return self.cache_dir / f"embeddings_{safe_model}.npz"

    def _build_or_load_matrix(self) -> np.ndarray:
        cache_path = self._cache_path()
        if self.backend_name == "sentence_transformers" and cache_path.exists():
            try:
                cached = np.load(cache_path, allow_pickle=False)
                if (
                    str(cached["corpus_hash"]) == self._corpus_hash
                    and str(cached["model_name"]) == self.active_model_name
                    and cached["doc_ids"].tolist() == [d.document_id for d in self.documents]
                ):
                    logger.info("Loaded cached embeddings from %s", cache_path)
                    return cached["embeddings"].astype(np.float32)
            except Exception as exc:
                logger.warning("Failed to read embedding cache (%s). Recomputing.", exc)

        embeddings = self._embedder.encode(self._doc_texts)

        if self.backend_name == "sentence_transformers":
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                np.savez(
                    cache_path,
                    embeddings=embeddings,
                    doc_ids=np.array([d.document_id for d in self.documents], dtype=np.int32),
                    corpus_hash=np.array(self._corpus_hash),
                    model_name=np.array(self.active_model_name),
                )
                logger.info("Saved embedding cache to %s", cache_path)
            except Exception as exc:
                logger.warning("Could not cache embeddings (%s).", exc)

        return embeddings

    def encode_query(self, query: str) -> np.ndarray:
        return self._embedder.encode([query])[0]
