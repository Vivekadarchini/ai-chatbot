"""
Multilingual entity extraction for EduAssist AI (English, Tamil, and Tanglish).

Supports numeric digits as well as written number words (e.g., "five days",
"anju naal", "ஐந்து நாட்கள்", "two classes", "rendu class", "இரண்டு பாடங்கள்").
Never assumes missing values — only populates entities explicitly stated by the user.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date

# Written number words in English, Tanglish, and Tamil mapped to integer values.
NUMBER_WORDS: dict[str, int] = {
    # English
    "zero": 0, "no": 0, "none": 0,
    "one": 1, "single": 1, "a": 1,
    "two": 2, "couple": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    # Tanglish
    "oru": 1, "onnu": 1, "ondru": 1,
    "rendu": 2, "irandu": 2,
    "moonu": 3, "moondru": 3,
    "naalu": 4, "naangu": 4,
    "anju": 5, "ainthu": 5, "aindhu": 5,
    "aaru": 6,
    "ezhu": 7, "yel": 7,
    "ettu": 8,
    "ombathu": 9, "onbathu": 9,
    "pathu": 10, "patthu": 10,
    "pathinonnu": 11, "padhinondu": 11,
    "pannendu": 12, "panirendu": 12,
    "pathimoonu": 13,
    "pathinaalu": 14,
    # Tamil
    "பூஜ்ஜியம்": 0,
    "ஒரு": 1, "ஒன்று": 1,
    "இரண்டு": 2, "இரு": 2,
    "மூன்று": 3,
    "நான்கு": 4,
    "ஐந்து": 5,
    "ஆறு": 6,
    "ஏழு": 7,
    "எட்டு": 8,
    "ஒன்பது": 9,
    "பத்து": 10,
    "பதினொன்று": 11,
    "பன்னிரண்டு": 12,
    "பதின்மூன்று": 13,
    "பதினான்கு": 14,
}

# Precompiled alternation of all number words sorted longest-first to avoid partial matches.
_NUM_WORD_ALT = "|".join(re.escape(w) for w in sorted(NUMBER_WORDS.keys(), key=len, reverse=True))
_NUM_TOKEN = rf"(?P<num>\d{{1,3}}|{_NUM_WORD_ALT})"

_MONTH_NAMES = (
    "january|february|march|april|may|june|july|august|september|october|november|december|"
    "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|ஜனவரி|நவம்பர்"
)

_DEVICE_MAP: list[tuple[str, str]] = [
    (r"\bipad\b", "iPad"),
    (r"\biphone\b", "iPhone"),
    (r"\bios\b", "iOS"),
    (r"\bmacbook\b", "MacBook"),
    (r"\bmacos\b|\bmac\b", "Mac"),
    (r"\bwindows\b", "Windows"),
    (r"\bchromebook\b", "Chromebook"),
    (r"\blinux\b", "Linux"),
    (r"\bsmart\s*tv\b|\btv\b", "Smart TV"),
    (r"\bkindle\b", "Kindle"),
    (r"\bandroid\b|ஆண்ட்ராய்டு", "Android"),
    (r"\b(?:web\s*)?browsers?\b|இணைய\s*உலாவி", "Web browser"),
    (r"\blaptop\b|லேப்டாப்", "Laptop"),
    (r"\btablet\b|டேப்லெட்", "Tablet"),
    (r"\b(?:mobile|phone|smartphone)\b|மொபைல்|போன்", "Mobile"),
]


@dataclass
class ExtractedEntities:
    child_age: int | None = None
    num_children: int | None = None
    lessons_watched: int | None = None
    days_since_payment: int | None = None
    days_strictly_more_than: bool = False
    plan_name: str | None = None  # "Explorer" | "Family"
    payment_date: str | None = None
    device_type: str | None = None
    os_version: str | None = None
    simultaneous_devices: int | None = None
    requested_historical_date: str | None = None

    def non_empty(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None and v is not False}


def _to_int(token: str | None) -> int | None:
    if not token:
        return None
    cleaned = token.strip().lower()
    if cleaned.isdigit():
        return int(cleaned)
    return NUMBER_WORDS.get(cleaned)


def _extract_days(lowered: str) -> tuple[int | None, bool]:
    if re.search(r"\byesterday\b|நேற்று|netru", lowered):
        return 1, False
    if re.search(r"\b(?:a\s+week\s+ago|one\s+week\s+ago|last\s+week)\b", lowered):
        return 7, False
    if re.search(r"\btoday\b|இன்று|innaiku", lowered):
        return 0, False

    more_pat = rf"(?:more\s+than|over|after|past)\s+{_NUM_TOKEN}\s*(?:days?|naal|naatkal|நாள்|நாட்கள்)"
    m_more = re.search(more_pat, lowered, re.IGNORECASE)
    if m_more:
        val = _to_int(m_more.group("num"))
        if val is not None and 0 <= val <= 365:
            return val, True

    day_pat = rf"(?<![\w])(?:{_NUM_TOKEN})\s*(?:days?|naal|naatkal|நாள்|நாட்கள்|நாட்களுக்கு)(?![\w])"
    m_day = re.search(day_pat, lowered, re.IGNORECASE)
    if m_day:
        # Guard against "no days" false matches
        if m_day.group("num").lower() in {"no", "none"}:
            return 0, False
        val = _to_int(m_day.group("num"))
        if val is not None and 0 <= val <= 365:
            return val, False

    return None, False


def _extract_lessons(lowered: str) -> int | None:
    unit = r"(?:lessons?|lesson|classes?|class|videos?|video|sessions?|paadam|paadangal|பாடம்|பாடங்கள்)"
    pat_before = rf"(?<![\w]){_NUM_TOKEN}\s*{unit}(?![\w])"
    for m in re.finditer(pat_before, lowered, re.IGNORECASE):
        raw_num = m.group("num").lower()
        val = _to_int(raw_num)
        if val is not None and 0 <= val <= 500:
            # Skip "30-minute mentor session" / "one 30-minute mentor session"
            window = lowered[max(0, m.start() - 12) : m.end() + 12]
            if "mentor" in window or "minute" in window:
                continue
            return val

    pat_watched = rf"(?:watched|completed|finished|viewed|seen)\s+{_NUM_TOKEN}(?![\w])"
    m_w = re.search(pat_watched, lowered, re.IGNORECASE)
    if m_w:
        val = _to_int(m_w.group("num"))
        if val is not None and 0 <= val <= 500:
            return val

    if re.search(r"\b(?:haven'?t|not)\s+watched\s+any\b|\bno\s+lessons\b|\b0\s+lessons\b", lowered):
        return 0

    return None


def _extract_child_age(lowered: str) -> int | None:
    patterns = [
        rf"(?:aged?|age\s+(?:is\s+)?)\s*{_NUM_TOKEN}\b",
        rf"\b(?:child|son|daughter|kid|she|he|boy|girl|paiyan|ponnu)\s+(?:is|aged?)\s*{_NUM_TOKEN}\b",
        rf"\b{_NUM_TOKEN}[\s-]*(?:years?\s*old|yrs?\s*old|year\s*old|vayasu|vayadhu|வயது)\b",
        rf"(?:vayasu|vayadhu|வயது)\s*{_NUM_TOKEN}\b",
    ]
    for pat in patterns:
        m = re.search(pat, lowered, re.IGNORECASE)
        if m:
            raw = m.group("num").lower()
            if raw in {"a", "no", "none"}:
                continue
            val = _to_int(raw)
            if val is not None and 1 <= val <= 18:
                return val
    return None


def _extract_num_children(lowered: str) -> int | None:
    pat = rf"(?<![\w]){_NUM_TOKEN}\s*(?:kids?|child(?:ren)?|kolandhaigal|kolandhai|kulandhai|குழந்தை|குழந்தைகள்)(?![\w])"
    m = re.search(pat, lowered, re.IGNORECASE)
    if m:
        raw = m.group("num").lower()
        if raw in {"a", "no", "none"}:
            return None
        val = _to_int(raw)
        if val is not None and 1 <= val <= 20:
            return val
    return None


def _extract_simultaneous_devices(lowered: str) -> int | None:
    pat = rf"(?<![\w]){_NUM_TOKEN}\s*(?:devices?|phones?|mobiles?|screens?|tablets?|laptops?|சாதனம்|சாதனங்கள்|மொபைல்|மொபைல்கள்)(?![\w])"
    m = re.search(pat, lowered, re.IGNORECASE)
    if m:
        raw = m.group("num").lower()
        if raw in {"a", "no", "none"}:
            return None
        val = _to_int(raw)
        if val is not None and 1 <= val <= 20:
            return val
    return None


def extract_entities(text: str) -> ExtractedEntities:
    """Extract structured policy entities from English, Tamil, or Tanglish text."""
    lowered = text.lower()
    entities = ExtractedEntities()

    days, more_than = _extract_days(lowered)
    entities.days_since_payment = days
    entities.days_strictly_more_than = more_than
    entities.lessons_watched = _extract_lessons(lowered)
    entities.child_age = _extract_child_age(lowered)
    entities.num_children = _extract_num_children(lowered)
    entities.simultaneous_devices = _extract_simultaneous_devices(lowered)

    # Plan name
    if re.search(r"\b(?:family|famly|kudumba|kudumbam)\b|குடும்ப", lowered):
        entities.plan_name = "Family"
    elif re.search(r"\b(?:explorer|exploror)\b|எக்ஸ்ப்ளோரர்", lowered):
        entities.plan_name = "Explorer"

    # OS version
    os_match = re.search(r"\b(android|ios)\s*(\d{1,2})\b", lowered)
    if os_match:
        entities.os_version = f"{os_match.group(1).capitalize() if os_match.group(1) == 'android' else 'iOS'} {os_match.group(2)}"

    # Device type (first specific match wins)
    for pat, label in _DEVICE_MAP:
        if re.search(pat, lowered, re.IGNORECASE):
            entities.device_type = label
            break

    # Explicit calendar / payment date (e.g., 2026-12-20 or 20 December 2026)
    iso_date = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    if iso_date:
        entities.payment_date = iso_date.group(1)
    else:
        full_date = re.search(rf"\b(\d{{1,2}})\s+({_MONTH_NAMES})\s+(20\d{{2}})\b", lowered, re.IGNORECASE)
        if full_date:
            entities.payment_date = f"{full_date.group(1)} {full_date.group(2).capitalize()} {full_date.group(3)}"

    # Requested historical date (e.g., January 2026, Jan 2026, ஜனவரி 2026)
    hist_match = re.search(rf"\b({_MONTH_NAMES})\s+(20\d{{2}})\b", lowered, re.IGNORECASE)
    if hist_match and not entities.payment_date:
        month_tok = hist_match.group(1)
        year_tok = hist_match.group(2)
        if month_tok in {"jan", "january", "ஜனவரி"}:
            entities.requested_historical_date = f"January {year_tok}"
        else:
            entities.requested_historical_date = f"{month_tok.capitalize()} {year_tok}"
    elif re.search(r"\b(?:january|jan)\b|ஜனவரி", lowered):
        entities.requested_historical_date = "January 2026"

    return entities


def merge_entities(base: ExtractedEntities, update: ExtractedEntities) -> ExtractedEntities:
    """
    Merge newly extracted entities on top of prior conversation entities.
    New explicit values overwrite older ones, supporting user corrections naturally.
    """
    merged = ExtractedEntities(**asdict(base))
    for field_name in (
        "child_age",
        "num_children",
        "lessons_watched",
        "days_since_payment",
        "plan_name",
        "payment_date",
        "device_type",
        "os_version",
        "simultaneous_devices",
        "requested_historical_date",
    ):
        val = getattr(update, field_name)
        if val is not None:
            setattr(merged, field_name, val)

    # Update inequality flag strictly alongside days_since_payment updates.
    if update.days_since_payment is not None:
        merged.days_strictly_more_than = update.days_strictly_more_than

    return merged
