"""Dynamic loader for the five policy TXT documents."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

MONTH_MAP = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

# Preferred canonical ID ordering so documented IDs remain stable across platforms.
CANONICAL_ORDER = {
    "fees_november_2026.txt": 1,
    "fees_january_2026.txt": 2,
    "refunds.txt": 3,
    "mentorship.txt": 4,
    "devices.txt": 5,
}


CANONICAL_DISPLAY_TITLES = {
    "fees_november_2026.txt": "Plans & Pricing",
    "fees_january_2026.txt": "January 2026 Pricing",
    "refunds.txt": "Refund Policy",
    "mentorship.txt": "Mentorship Policy",
    "devices.txt": "Device Policy",
}


@dataclass
class PolicyDocument:
    """Single policy document treated as one retrieval chunk."""

    document_id: int
    filename: str
    title: str
    display_title: str
    topic: str
    content: str
    effective_date: str | None
    is_superseded: bool = False
    superseded_by: int | None = None

    @property
    def sentences(self) -> list[str]:
        """Return normalized sentences preserving original wording."""
        normalized = " ".join(line.strip() for line in self.content.splitlines() if line.strip())
        parts = re.split(r"(?<=[.!?])\s+", normalized)
        return [part.strip() for part in parts if part.strip()]

    @property
    def searchable_text(self) -> str:
        """Rich text used solely for embedding (preserves original content verbatim)."""
        date_hint = f" Effective date: {self.effective_date}." if self.effective_date else ""
        return f"{self.title}.{date_hint}\n{self.content}"


def _extract_effective_date(text: str) -> str | None:
    """Parse dates such as '1 November 2026' or 'January 2026' into ISO format."""
    full_match = re.search(
        r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b",
        text,
        re.IGNORECASE,
    )
    if full_match:
        day = int(full_match.group(1))
        month = MONTH_MAP[full_match.group(2).lower()]
        year = int(full_match.group(3))
        return date(year, month, day).isoformat()

    month_year_match = re.search(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b",
        text,
        re.IGNORECASE,
    )
    if month_year_match:
        month = MONTH_MAP[month_year_match.group(1).lower()]
        year = int(month_year_match.group(2))
        return date(year, month, 1).isoformat()

    return None


def _derive_topic(filename: str, text: str) -> str:
    """Assign a topic label used for version conflict resolution."""
    stem = Path(filename).stem.lower()
    first_word = re.split(r"[_\-\s]", stem)[0]
    if first_word in {"fees", "pricing", "fee", "price"} or text.lower().startswith("fees"):
        return "fees"
    if "refund" in stem or text.lower().startswith("refund"):
        return "refunds"
    if "mentor" in stem or text.lower().startswith("mentor"):
        return "mentorship"
    if "device" in stem or text.lower().startswith("device"):
        return "devices"
    return first_word or "general"


def _derive_title(filename: str, topic: str, effective_date: str | None) -> str:
    """Build a human-readable document title from metadata."""
    if topic == "fees" and effective_date:
        parsed = date.fromisoformat(effective_date)
        return f"Fees - {parsed.strftime('%B %Y')}"
    stem = Path(filename).stem.replace("_", " ").replace("-", " ")
    return " ".join(word.capitalize() for word in stem.split())


def load_documents(documents_dir: Path) -> list[PolicyDocument]:
    """Load all UTF-8 TXT documents dynamically and resolve topic versions."""
    if not documents_dir.exists():
        raise FileNotFoundError(f"Documents directory not found: {documents_dir}")

    txt_files = sorted(
        documents_dir.glob("*.txt"),
        key=lambda p: (CANONICAL_ORDER.get(p.name, 999), p.name),
    )
    if not txt_files:
        raise ValueError(f"No .txt documents found in: {documents_dir}")

    documents: list[PolicyDocument] = []
    for idx, path in enumerate(txt_files, start=1):
        content = path.read_text(encoding="utf-8").strip()
        effective_date = _extract_effective_date(content)
        topic = _derive_topic(path.name, content)
        title = _derive_title(path.name, topic, effective_date)
        display_title = CANONICAL_DISPLAY_TITLES.get(path.name, title)
        doc_id = CANONICAL_ORDER.get(path.name, idx)
        documents.append(
            PolicyDocument(
                document_id=doc_id,
                filename=path.name,
                title=title,
                display_title=display_title,
                topic=topic,
                content=content,
                effective_date=effective_date,
            )
        )

    # Sort deterministically by document_id.
    documents.sort(key=lambda d: d.document_id)

    # Resolve superseded versions within each topic based on effective_date.
    by_topic: dict[str, list[PolicyDocument]] = {}
    for doc in documents:
        by_topic.setdefault(doc.topic, []).append(doc)

    for topic_docs in by_topic.values():
        dated = [d for d in topic_docs if d.effective_date]
        if len(dated) > 1:
            dated.sort(key=lambda d: d.effective_date or "", reverse=True)
            latest = dated[0]
            for older in dated[1:]:
                older.is_superseded = True
                older.superseded_by = latest.document_id

    return documents


def compute_corpus_hash(documents: list[PolicyDocument]) -> str:
    """Compute a deterministic SHA-256 fingerprint for embedding cache validation."""
    hasher = hashlib.sha256()
    for doc in sorted(documents, key=lambda d: d.document_id):
        hasher.update(f"{doc.document_id}|{doc.filename}|".encode("utf-8"))
        hasher.update(doc.content.encode("utf-8"))
        hasher.update(b"\n---\n")
    return hasher.hexdigest()
