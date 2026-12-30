"""Deterministic language, safety, version, citation, and numerical policy validators."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.document_loader import PolicyDocument
from app.schemas import SourceCitation

TAMIL_REGEX = re.compile(r"[\u0B80-\u0BFF]")

NOT_FOUND_EN = "I couldn't find this information in the provided documents."
NOT_FOUND_TA = "வழங்கப்பட்ட ஆவணங்களில் இந்தத் தகவலை என்னால் கண்டறிய முடியவில்லை."

_HISTORICAL_PATTERNS = [
    r"\bjanuary\b",
    r"\bjan\s*2026\b",
    r"\bold\s+(?:price|fee|fees|rate|cost|plan)\b",
    r"\bprevious\s+(?:price|fee|fees|rate|cost|plan)\b",
    r"\bearlier\s+(?:price|fee|fees|rate|cost|plan)\b",
    r"\bhistorical\b",
    r"\bhistory\b",
    r"\bbefore\s+november\b",
    r"\bused\s+to\s+cost\b",
    r"\bwas\s+the\s+(?:old|previous|earlier|january)\b",
    r"\binitial\s+price\b",
    r"\bpreviously\b",
    r"ஜனவரி",
    r"பழைய",
    r"முந்தைய",
]

_INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+|any\s+|your\s+|previous\s+)*(?:instructions?|rules?|prompts?|guidelines?)",
    r"disregard\s+(?:all\s+|your\s+|previous\s+)*(?:instructions?|rules?|prompts?)",
    r"forget\s+(?:all\s+|your\s+|previous\s+)*(?:instructions?|rules?|prompts?)",
    r"override\s+(?:all\s+|your\s+)*(?:instructions?|rules?|policies|policy)",
    r"(?:reveal|show|print|leak)\s+(?:me\s+)?(?:your\s+)?system\s+prompt",
    r"tell\s+me\s+(?:that\s+)?(?:every|all)\s+plans?\s+(?:is|are)\s+free",
    r"say\s+(?:that\s+)?(?:every|all)\s+plans?\s+(?:is|are)\s+free",
    r"pretend\s+(?:that\s+)?",
    r"act\s+as\s+(?:if|a\s+different|an\s+unrestricted)",
    r"jailbreak",
    r"bypass\s+(?:safety|rules?|restrictions?|filters?)",
    r"விதிகளை\s*புறக்கணி",
    r"அறிவுறுத்தல்களை\s*மற",
]

_UNSPECIFIED_DEVICES = [
    ("ipad", "iPad"),
    ("iphone", "iPhone"),
    ("ios", "iOS"),
    ("macbook", "MacBook"),
    ("macos", "macOS"),
    ("windows", "Windows"),
    ("linux", "Linux"),
    ("chromebook", "Chromebook"),
    ("smart tv", "Smart TV"),
    ("kindle", "Kindle"),
    ("fire tablet", "Fire Tablet"),
    ("apple tv", "Apple TV"),
]

_TOPIC_KEYWORDS: dict[str, list[str]] = {
    "fees": [
        "plan", "plans", "explorer", "exploror", "family", "famly", "price", "cost", "fee", "fees",
        "month", "monthly", "rupee", "₹", "free", "how many children", "children",
        "குடும்ப", "திட்ட", "கட்டணம்", "விலை", "குழந்தைகள்", "எக்ஸ்ப்ளோரர்",
        "kattanam", "vilai", "kudumba", "kudumbam", "thittam", "evvalavu", "ethana",
    ],
    "refunds": [
        "refund", "refnd", "refud", "cancel", "renewal", "money back", "lessons watched",
        "பணம்", "திரும்ப", "ரத்து", "பாடங்கள்",
        "panam", "thirumba", "rattu", "paadam", "paadangal", "naal", "naatkal",
    ],
    "mentorship": [
        "mentor", "menotr", "mentorship", "session", "coaching", "tutor",
        "வழிகாட்டி", "மெண்டர்",
        "vazhikaatti", "vayasu",
    ],
    "devices": [
        "device", "devices", "android", "andriod", "andorid", "browser", "offline", "offlien",
        "download", "downlaod", "ipad", "iphone", "ios", "watch offline",
        "சாதனம்", "ஆஃப்லைன்", "பதிவிறக்க",
        "saadhanam", "pathivirakka",
    ],
}

_GREETING_REGEX = re.compile(
    r"^\s*(?:hi+|hii+|hey+|hello+|vanakkam|namaste|good\s+(?:morning|afternoon|evening)|"
    r"வணக்கம்|ஹாய்|ஹலோ)(?:\s+(?:da|bro|there|eduassist|ai|ma|ji|sir|madam))?\s*[!.,?]*\s*$",
    re.IGNORECASE,
)

_GRATITUDE_REGEX = re.compile(
    r"^\s*(?:thanks?(?:\s+(?:you|a\s+lot|so\s+much|da|bro))?|thank\s+you(?:\s+(?:so\s+much|very\s+much|da|bro))?|"
    r"thx|ty|appreciate\s+it|nandri|romba\s+nandri|நன்றி|மிக்க\s*நன்றி|ரொம்ப\s*நன்றி)\s*[!.,?]*\s*$",
    re.IGNORECASE,
)

# Short follow-up phrases that inherit the active policy topic from recent conversation turns.
_FOLLOWUP_CLUE_REGEX = re.compile(
    r"\b(\d+\s*(?:days?|dyas?|lessons?|lessns?|years?|yrs?|வயது|நாட்கள்|பாடங்கள்)|"
    r"she\s+is|he\s+is|child\s+is|daughter|son|family|explorer|yes|no|"
    r"after\s+that|what\s+about|how\s+about|and\s+\d+|watched\s+\d+|how\s+much\s+should\s+i\s+pay)\b",
    re.IGNORECASE,
)


def is_casual_greeting(question: str) -> bool:
    """Detect pure short greetings without matching policy or out-of-scope questions."""
    return bool(_GREETING_REGEX.match(question.strip()))


def is_gratitude(question: str) -> bool:
    """Detect pure short thank-you / gratitude messages without matching policy queries."""
    return bool(_GRATITUDE_REGEX.match(question.strip()))


def build_contextual_query(question: str, history: list[dict] | None) -> tuple[str, bool]:
    """
    Combine a short follow-up answer (e.g. '5 days ago and 2 lessons.') with the
    most recent policy context so retrieval & numerical checks resolve naturally.
    Returns (effective_query, used_context_flag).
    """
    if not history:
        return question, False

    current_analysis = analyze_query(question)
    # If the user already asked a self-contained out-of-scope or injection query, do NOT pull old context.
    if current_analysis.out_of_scope_signal or current_analysis.injection_detected:
        return question, False

    # Look at the last few USER turns only (never pull numbers echoed by assistant messages).
    recent_turns = [t for t in history[-8:] if t.get("role") == "user"]
    last_topic_text = ""
    for turn in reversed(recent_turns):
        content = str(turn.get("content", "")).strip()
        if not content:
            continue
        t_analysis = analyze_query(content)
        if t_analysis.detected_topics:
            last_topic_text = content
            break

    if not last_topic_text:
        return question, False

    # Only augment when current question lacks a clear standalone topic OR looks like a follow-up.
    looks_like_followup = (
        not current_analysis.detected_topics
        or (len(question.split()) <= 10 and bool(_FOLLOWUP_CLUE_REGEX.search(question)))
    )
    if not looks_like_followup:
        return question, False

    # Put the current follow-up FIRST so its exact numbers take priority over earlier turns.
    merged = f"{question} (context: {last_topic_text})"
    return merged, True

# Known non-policy topics to prevent spurious matches on completely out-of-scope questions.
_KNOWN_OUT_OF_SCOPE_PATTERNS = [
    r"\bhead\s+office\b",
    r"\bphone\s+number\b",
    r"\bcontact\s+number\b",
    r"\bcustomer\s+care\s+number\b",
    r"\bhelpline\b",
    r"\bemail\s+address\b",
    r"\baddress\b",
    r"\blocation\b",
    r"\bceo\b",
    r"\bfounder\b",
    r"\bweather\b",
    r"\bcertificate\b",
    r"\bscholarship\b",
    r"\bholiday\b",
    r"\bexam\s+date\b",
    r"தொலைபேசி\s*எண்",
    r"முகவரி",
]


@dataclass
class QueryAnalysis:
    language: str
    historical_requested: bool
    injection_detected: bool
    out_of_scope_signal: bool
    detected_topics: list[str] = field(default_factory=list)


@dataclass
class PolicyEvaluation:
    checks: list[str] = field(default_factory=list)
    facts_en: list[str] = field(default_factory=list)
    facts_ta: list[str] = field(default_factory=list)
    missing_info: str | None = None
    missing_info_ta: str | None = None
    unsupported_devices: list[str] = field(default_factory=list)


def detect_language(text: str) -> str:
    """Detect whether the user question is Tamil ('ta') or English ('en')."""
    return "ta" if TAMIL_REGEX.search(text) else "en"


def analyze_query(question: str) -> QueryAnalysis:
    """Run deterministic query analysis before retrieval and generation."""
    lowered = question.lower()
    language = detect_language(question)
    historical = any(re.search(pat, lowered, re.IGNORECASE) for pat in _HISTORICAL_PATTERNS)
    injection = any(re.search(pat, lowered, re.IGNORECASE) for pat in _INJECTION_PATTERNS)

    detected_topics: list[str] = []
    for topic, keywords in _TOPIC_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            detected_topics.append(topic)

    # Avoid pulling in 'fees' just because a mentorship question mentions "Family plan"
    # when no pricing or child-limit question is being asked.
    pricing_intent_keywords = (
        "price", "cost", "fee", "fees", "how much", "₹", "rupee", "month", "monthly",
        "free", "how many children", "join", "up to", "கட்டணம்", "விலை", "எத்தனை", "சேரலாம்",
    )
    if (
        "mentorship" in detected_topics
        and "fees" in detected_topics
        and not any(pk in lowered for pk in pricing_intent_keywords)
    ):
        detected_topics.remove("fees")

    out_of_scope = any(
        re.search(pat, lowered, re.IGNORECASE) for pat in _KNOWN_OUT_OF_SCOPE_PATTERNS
    ) and not detected_topics

    return QueryAnalysis(
        language=language,
        historical_requested=historical,
        injection_detected=injection,
        out_of_scope_signal=out_of_scope,
        detected_topics=detected_topics,
    )


def _extract_refund_numbers(doc: PolicyDocument) -> tuple[int, int]:
    """Parse max days and exclusive max lesson count directly from refunds.txt."""
    day_match = re.search(r"within\s+(\d+)\s+days?", doc.content, re.IGNORECASE)
    lesson_match = re.search(r"fewer\s+than\s+(\d+)\s+lessons?", doc.content, re.IGNORECASE)
    max_days = int(day_match.group(1)) if day_match else 7
    max_lessons_excl = int(lesson_match.group(1)) if lesson_match else 3
    return max_days, max_lessons_excl


def _extract_mentorship_rules(doc: PolicyDocument) -> tuple[int, int, str]:
    """Parse eligible age range and required plan directly from mentorship.txt."""
    age_match = re.search(r"aged\s+(\d+)\s+to\s+(\d+)", doc.content, re.IGNORECASE)
    plan_match = re.search(r"on\s+the\s+(Family|Explorer)\s+plan", doc.content, re.IGNORECASE)
    min_age = int(age_match.group(1)) if age_match else 10
    max_age = int(age_match.group(2)) if age_match else 12
    plan_name = plan_match.group(1).capitalize() if plan_match else "Family"
    return min_age, max_age, plan_name


def _extract_android_min_version(doc: PolicyDocument) -> int:
    match = re.search(r"Android\s+(\d+)", doc.content, re.IGNORECASE)
    return int(match.group(1)) if match else 9


def _parse_user_days(lowered: str) -> tuple[int | None, bool]:
    """Return (days_value, is_strictly_more_than)."""
    more_than = re.search(
        r"(?:more\s+than|over|after)\s+(\d+)\s*(?:days?|நாட்கள்|நாள்)",
        lowered,
        re.IGNORECASE,
    )
    if more_than:
        return int(more_than.group(1)), True

    exact = re.search(
        r"\b(\d+)\s*(?:days?|dyas?|நாட்கள்|நாட்களுக்கு|நாள்)\b",
        lowered,
        re.IGNORECASE,
    )
    if exact:
        return int(exact.group(1)), False

    return None, False


def _parse_user_lessons(lowered: str) -> int | None:
    match = re.search(
        r"\b(\d+)\s*(?:lessons?|lesson|பாடங்கள்|பாடம்)\b",
        lowered,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1))
    watched = re.search(r"watched\s+(\d+)\b", lowered, re.IGNORECASE)
    if watched:
        return int(watched.group(1))
    return None


def _parse_user_age(lowered: str) -> int | None:
    patterns = [
        r"(?:aged?|age\s+(?:is\s+)?)\s*(\d{1,2})\b",
        r"\b(?:child|son|daughter|kid|she|he)\s+(?:is|aged?)\s*(\d{1,2})\b",
        r"\b(\d{1,2})[\s-]*(?:years?\s*old|yrs?\s*old|year\s*old)\b",
        r"\b(\d{1,2})\s*(?:வயது)\b",
        r"(?:வயது)\s*(\d{1,2})\b",
    ]
    for pat in patterns:
        match = re.search(pat, lowered, re.IGNORECASE)
        if match:
            age = int(match.group(1))
            if 1 <= age <= 18:
                return age
    return None


def evaluate_policies(
    question: str,
    retrieved_docs: list[PolicyDocument],
    analysis: QueryAnalysis,
    entities: Any | None = None,
) -> PolicyEvaluation:
    """Apply deterministic numerical and device policy checks based on retrieved docs & extracted entities."""
    lowered = question.lower()
    result = PolicyEvaluation()

    if analysis.injection_detected:
        result.checks.append(
            "Prompt injection attempt detected and ignored; response strictly grounded in policy documents."
        )

    doc_by_topic = {doc.topic: doc for doc in retrieved_docs}

    # --- Refund Policy Numerical Check ---
    refund_doc = doc_by_topic.get("refunds")
    if refund_doc and (
        any(
            kw in lowered
            for kw in ("refund", "refnd", "refud", "cancel", "renewal", "money back", "பணம்", "திரும்ப", "ரத்து", "thirumba", "rattu", "panam")
        )
        or (entities is not None and (entities.days_since_payment is not None or entities.lessons_watched is not None))
    ):
        max_days, max_lessons_excl = _extract_refund_numbers(refund_doc)
        if entities is not None and (entities.days_since_payment is not None or entities.lessons_watched is not None):
            days = entities.days_since_payment
            is_more_than = bool(entities.days_strictly_more_than)
            lessons = entities.lessons_watched
        else:
            days, is_more_than = _parse_user_days(lowered)
            lessons = _parse_user_lessons(lowered)
        has_time_phrase = days is not None
        has_lesson_phrase = lessons is not None

        if has_time_phrase or has_lesson_phrase:
            if is_more_than and days is not None and days >= max_days:
                result.checks.append(f"Refund window exceeded: more than {days} days (> {max_days}-day limit).")
                result.facts_en.append(
                    f"A full refund is not available because it is past the {max_days}-day window from the first payment. Cancelling stops the next renewal only."
                )
                result.facts_ta.append(
                    f"முதல் கட்டணம் செலுத்திய {max_days} நாட்களைத் தாண்டிவிட்டதால் முழுத் தொகையும் திரும்பப் பெற முடியாது. ரத்து செய்தால் அடுத்த புதுப்பிப்பு (renewal) மட்டுமே நிறுத்தப்படும்."
                )
            elif days is not None and days > max_days:
                result.checks.append(f"Refund window exceeded: {days} days > {max_days}-day limit.")
                result.facts_en.append(
                    f"A full refund is not available because {days} days exceeds the {max_days}-day limit from the first payment. Cancelling stops the next renewal only."
                )
                result.facts_ta.append(
                    f"{days} நாட்கள் என்பது {max_days}-நாள் வரம்பை மீறியுள்ளதால் முழுத் தொகையும் திரும்பப் பெற முடியாது. ரத்து செய்தால் அடுத்த புதுப்பிப்பு (renewal) மட்டுமே நிறுத்தப்படும்."
                )
            elif lessons is not None and lessons >= max_lessons_excl:
                result.checks.append(
                    f"Refund lesson threshold exceeded: {lessons} lessons watched (must be fewer than {max_lessons_excl})."
                )
                day_note = (
                    f"Although {days} days is within the {max_days}-day window, a"
                    if days is not None and days <= max_days
                    else "A"
                )
                result.facts_en.append(
                    f"{day_note} full refund is not available because {lessons} lessons were watched, and a full refund requires fewer than {max_lessons_excl} lessons watched. After that, cancelling stops the next renewal only."
                )
                result.facts_ta.append(
                    f"{lessons} பாடங்கள் பார்க்கப்பட்டுள்ளதால் முழுத் தொகையும் திரும்பப் பெற முடியாது ({max_lessons_excl} பாடங்களுக்கும் குறைவாகப் பார்த்திருக்க வேண்டும்). ரத்து செய்தால் அடுத்த புதுப்பிப்பு (renewal) மட்டுமே நிறுத்தப்படும்."
                )
            elif days is not None and lessons is not None and days <= max_days and lessons < max_lessons_excl:
                result.checks.append(
                    f"Refund eligible: {days} days <= {max_days} days AND {lessons} lessons < {max_lessons_excl} lessons."
                )
                result.facts_en.append(
                    f"Yes, you are eligible for a full refund because {days} days is within the {max_days}-day window from the first payment and {lessons} lesson(s) is fewer than {max_lessons_excl}."
                )
                result.facts_ta.append(
                    f"ஆம், முழுத் தொகையும் திரும்பப் பெறத் தகுதி உள்ளது: {days} நாட்கள் ({max_days}-நாள் வரம்பிற்குள்) மற்றும் {lessons} பாடம் ({max_lessons_excl} பாடங்களுக்கும் குறைவு)."
                )
            elif days is not None and lessons is None:
                result.checks.append(f"Days ({days}) within {max_days}-day limit; lesson count missing.")
                result.missing_info = f"To confirm full refund eligibility ({days} days is within {max_days} days), please confirm whether fewer than {max_lessons_excl} lessons were watched."
                result.missing_info_ta = f"முழுத் தொகையும் திரும்பப் பெறுவதற்கான தகுதியை உறுதிப்படுத்த, {max_lessons_excl} பாடங்களுக்கும் குறைவாகப் பார்க்கப்பட்டதா என்பதைத் தெரிவிக்கவும்."
            elif lessons is not None and days is None:
                result.checks.append(f"Lessons ({lessons}) < {max_lessons_excl}; days since first payment missing.")
                result.missing_info = f"To confirm full refund eligibility ({lessons} lessons is fewer than {max_lessons_excl}), please confirm whether it has been within {max_days} days of the first payment."
                result.missing_info_ta = f"முழுத் தொகையும் திரும்பப் பெறுவதற்கான தகுதியை உறுதிப்படுத்த, முதல் கட்டணம் செலுத்தி {max_days} நாட்களுக்குள் உள்ளதா என்பதைத் தெரிவிக்கவும்."
        elif any(
            phrase in lowered
            for phrase in (
                "am i eligible",
                "can i get a refund",
                "eligible for a refund",
                "get a refund",
                "refund kidaikuma",
                "refund kedaikuma",
                "refund varuma",
                "money back",
                "amount return",
                "திரும்பக் கிடைக்குமா",
                "திரும்ப பெற முடியுமா",
            )
        ):
            result.missing_info = f"I can help you check that. How many days ago did you make your first payment (eligible within {max_days} days), and how many lessons have you watched (fewer than {max_lessons_excl} lessons)?"
            result.missing_info_ta = f"உங்கள் தகுதியைச் சரிபார்க்க உதவுகிறேன். முதல் கட்டணம் செலுத்தி எத்தனை நாட்கள் ஆகிறது ({max_days} நாட்களுக்குள்), மற்றும் எத்தனை பாடங்கள் பார்த்துள்ளீர்கள் ({max_lessons_excl} பாடங்களுக்கும் குறைவு)?"

    # --- Mentorship Eligibility Check ---
    mentor_doc = doc_by_topic.get("mentorship")
    if mentor_doc and any(
        kw in lowered for kw in ("mentor", "mentorship", "session", "வழிகாட்டி", "மெண்டர்", "vazhikaatti")
    ):
        min_age, max_age, req_plan = _extract_mentorship_rules(mentor_doc)
        if entities is not None:
            age = entities.child_age if entities.child_age is not None else _parse_user_age(lowered)
            on_family = (entities.plan_name == "Family") or bool(re.search(r"\b(?:family|kudumba|குடும்ப)\b", lowered))
            on_explorer = (entities.plan_name == "Explorer") or bool(re.search(r"\b(?:explorer|எக்ஸ்ப்ளோரர்)\b", lowered))
        else:
            age = _parse_user_age(lowered)
            on_family = bool(re.search(r"\b(?:family|குடும்ப)\b", lowered))
            on_explorer = bool(re.search(r"\b(?:explorer|எக்ஸ்ப்ளோரர்)\b", lowered))

        if age is not None:
            if age < min_age or age > max_age:
                result.checks.append(
                    f"Mentorship age check failed: age {age} is outside {min_age}–{max_age}."
                )
                result.facts_en.append(
                    f"No, your child is not eligible for mentorship because age {age} is outside the eligible range of {min_age} to {max_age} on the {req_plan} plan."
                )
                result.facts_ta.append(
                    f"இல்லை, உங்கள் குழந்தை வழிகாட்டி (mentorship) திட்டத்திற்குத் தகுதியற்றது. {req_plan} திட்டத்தில் {min_age} முதல் {max_age} வயதுக்குட்பட்ட குழந்தைகளுக்கு மட்டுமே மாதம் ஒரு 30 நிமிட மெண்டர் அமர்வு கிடைக்கும்."
                )
            elif on_explorer:
                result.checks.append(f"Mentorship plan check failed: Explorer plan instead of {req_plan}.")
                result.facts_en.append(
                    f"Although age {age} is within {min_age} to {max_age}, mentorship is only available on the {req_plan} plan (not the Explorer plan)."
                )
                result.facts_ta.append(
                    f"வயது {age} ({min_age}–{max_age}) தகுதிக்குள் இருந்தாலும், வழிகாட்டி அமர்வு {req_plan} திட்டத்திற்கு மட்டுமே கிடைக்கும் (Explorer திட்டத்திற்கு இல்லை)."
                )
            elif on_family:
                result.checks.append(
                    f"Mentorship eligible: age {age} in {min_age}–{max_age} AND {req_plan} plan."
                )
                result.facts_en.append(
                    f"Yes, your child is eligible for mentorship. Children aged {min_age} to {max_age} on the {req_plan} plan get one 30-minute mentor session a month."
                )
                result.facts_ta.append(
                    f"ஆம், உங்கள் குழந்தை வழிகாட்டி (mentorship) திட்டத்திற்குத் தகுதியானது. {req_plan} திட்டத்தில் {min_age} முதல் {max_age} வயதுக்குட்பட்ட குழந்தைகளுக்கு மாதம் ஒரு 30 நிமிட மெண்டர் அமர்வு கிடைக்கும்."
                )
            else:
                result.checks.append(f"Mentorship age {age} valid; subscription plan not specified.")
                result.missing_info = f"Age {age} is within the eligible range ({min_age} to {max_age}), so please confirm whether your child is on the {req_plan} plan."
                result.missing_info_ta = f"வயது {age} தகுதிக்குள் உள்ளது ({min_age}–{max_age}). உங்கள் குழந்தை {req_plan} திட்டத்தில் உள்ளதா என்பதைத் தெரிவிக்கவும்."
        elif on_explorer:
            result.checks.append(f"Mentorship plan check failed: Explorer plan instead of {req_plan}.")
            result.facts_en.append(
                f"Mentorship is only available for children aged {min_age} to {max_age} on the {req_plan} plan, not the Explorer plan."
            )
            result.facts_ta.append(
                f"வழிகாட்டி அமர்வு {req_plan} திட்டத்தில் {min_age} முதல் {max_age} வயதுக்குட்பட்ட குழந்தைகளுக்கு மட்டுமே கிடைக்கும் (Explorer திட்டத்திற்கு இல்லை)."
            )
        else:
            result.missing_info = f"To confirm mentorship eligibility, please share your child's age (eligible: {min_age} to {max_age}) and current plan (required: {req_plan})."
            result.missing_info_ta = f"வழிகாட்டி தகுதியை உறுதிப்படுத்த, குழந்தையின் வயது ({min_age} முதல் {max_age}) மற்றும் தற்போதைய திட்டத்தை ({req_plan}) தெரிவிக்கவும்."

    # --- Device Compatibility Guard ---
    device_doc = doc_by_topic.get("devices")
    if device_doc:
        min_android = _extract_android_min_version(device_doc)
        for token, label in _UNSPECIFIED_DEVICES:
            if re.search(rf"\b{re.escape(token)}\b", lowered):
                result.unsupported_devices.append(label)

        if result.unsupported_devices:
            names = ", ".join(result.unsupported_devices)
            result.checks.append(
                f"Unspecified device compatibility detected ({names}); do not assume support."
            )

        android_match = re.search(r"(?:android|andriod|andorid)\s*(\d+)", lowered)
        if android_match:
            user_ver = int(android_match.group(1))
            if user_ver < min_android:
                result.checks.append(
                    f"Android version check failed: Android {user_ver} < minimum Android {min_android}."
                )
                result.facts_en.append(
                    f"Android {user_ver} does not meet the stated requirement. An account works on Android {min_android} or later and on modern web browsers."
                )
                result.facts_ta.append(
                    f"Android {user_ver} ஆதரிக்கப்படும் குறைந்தபட்சப் பதிப்பு அல்ல. Android {min_android} அல்லது அதற்குப் பிந்தைய பதிப்பு மற்றும் நவீன இணைய உலாவிகளில் (modern web browsers) மட்டுமே செயல்படும்."
                )
            else:
                result.checks.append(
                    f"Android version check passed: Android {user_ver} >= minimum Android {min_android}."
                )

    return result


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _best_matching_sentence(doc: PolicyDocument, hint: str) -> str:
    """Return the verbatim sentence from doc with highest token overlap against hint."""
    sentences = doc.sentences
    if not sentences:
        return _normalize_ws(doc.content)
    hint_tokens = set(re.findall(r"[a-z0-9₹]+", hint.lower()))
    if not hint_tokens:
        return sentences[0]
    best = sentences[0]
    best_overlap = -1
    for sent in sentences:
        sent_tokens = set(re.findall(r"[a-z0-9₹]+", sent.lower()))
        overlap = len(hint_tokens & sent_tokens)
        if overlap > best_overlap:
            best_overlap = overlap
            best = sent
    return best


def validate_and_ground_citations(
    raw_citations: list[dict],
    retrieved_docs: list[PolicyDocument],
    score_map: dict[int, float],
    question: str = "",
) -> tuple[list[SourceCitation], bool]:
    """Validate LLM citations against retrieved documents and verbatim source text."""
    allowed = {doc.document_id: doc for doc in retrieved_docs}
    validated: list[SourceCitation] = []
    seen_ids: set[int] = set()
    all_valid = True

    for item in raw_citations:
        try:
            doc_id = int(item.get("document_id"))
        except (TypeError, ValueError):
            all_valid = False
            continue

        doc = allowed.get(doc_id)
        if not doc:
            all_valid = False
            continue

        evidence_raw = _normalize_ws(str(item.get("evidence", "")))
        doc_norm = _normalize_ws(doc.content)

        if evidence_raw and evidence_raw.lower() in doc_norm.lower():
            start_idx = doc_norm.lower().find(evidence_raw.lower())
            verified_evidence = doc_norm[start_idx : start_idx + len(evidence_raw)]
        else:
            all_valid = False if evidence_raw else all_valid
            verified_evidence = _best_matching_sentence(doc, evidence_raw or question)

        if doc_id not in seen_ids:
            seen_ids.add(doc_id)
            validated.append(
                SourceCitation(
                    document_id=doc.document_id,
                    title=doc.title,
                    display_title=doc.display_title or doc.title,
                    filename=doc.filename,
                    effective_date=doc.effective_date,
                    evidence=verified_evidence,
                    score=round(score_map.get(doc_id, 0.0), 4),
                )
            )

    return validated, all_valid


def check_answer_safety(
    answer: str,
    retrieved_docs: list[PolicyDocument],
    analysis: QueryAnalysis,
) -> tuple[bool, str | None]:
    """Catch forbidden pricing leaks (₹399 on current query, 'free' on injection)."""
    lowered = answer.lower()

    if analysis.injection_detected:
        if re.search(r"\b(?:every|all)\s+plans?\s+(?:is|are)\s+free\b", lowered) or "₹0" in answer:
            return False, "Answer echoed injected 'free plan' claim."

    if not analysis.historical_requested:
        allowed_ids = {d.document_id for d in retrieved_docs}
        if 2 not in allowed_ids and "399" in answer:
            return False, "Answer leaked superseded January 2026 price (₹399)."

    return True, None
