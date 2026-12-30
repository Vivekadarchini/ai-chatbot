"""
Conversational enrollment requirement-gathering & policy-grounded plan advisor.

Strictly uses ONLY facts loaded from the original five policy documents:
  - Doc 1 (Fees - November 2026): Explorer ₹499/mo (1 child), Family ₹799/mo (up to 3 children)
  - Doc 4 (Mentorship): Children aged 10–12 on Family plan get one 30-min mentor session/month
  - Doc 5 (Devices): 2 simultaneous devices, Android 9+/modern browsers, no offline downloads

Never invents admission procedures, enrollment links, discounts, courses, or age limits.
Never collects unnecessary PII (names, phone numbers, addresses, payment details).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.document_loader import PolicyDocument
from app.entity_extractor import NUMBER_WORDS, ExtractedEntities

_ENROLLMENT_PATTERNS = [
    r"\b(?:enrol+l?|enrol+ment|admis+ion|admit)\b",
    r"\bwants?\s+to\s+join\b",
    r"\bjoin\s+(?:my|our)\s+(?:child|kid|son|daughter|children|kids|boy|girl)\b",
    r"\blooking\s+for\s+(?:a\s+)?(?:course|plan|program|classes|class|subscription)\b",
    r"\b(?:which|what|right|best|suitable|recommend|suggest|choose)\s+(?:learning\s+)?plan\b",
    r"\bplan\s+(?:recommendation|for\s+my\s+(?:family|child|kid|kids|son|daughter|children))\b",
    r"\b(?:sign\s*up|register)\b",
    r"\bhow\s+(?:do\s+i|to|can\s+i)\s+(?:join|enrol+l?|start|subscribe|register)\b",
    # Tanglish (including natural typos & informal phrasing)
    r"\b(?:serk+anum|seranum|serthu\s*vidanum|join\s*pan+anum|admission\s*venum|add\s*pan+anum)\b",
    r"\b(?:enn?oda|en)\s+(?:ponn?a|ponn?uku|paiy+anuku|paiy+ana|magal|magan|kulandhai|kolandhai)\b.*\b(?:serk?|join|admission|course|plan|venum)\b",
    r"\b(?:course|plan)\s+venum\b",
    r"\b(?:endha|entha)\s+plan\b",
    # Tamil
    r"சேர்க்க|சேர\s*வேண்டும்|சேரனும்|சேர்க்கணும்|சேர்க்கவும்|அட்மிஷன்|எந்தத்?\s*திட்டம்|சிறந்த\s*திட்டம்|திட்டம்\s*வேண்டும்",
]

_ACTION_REQUEST_PATTERNS = [
    r"\bhow\s+(?:do\s+i|to|can\s+i)\s+(?:enrol+l?|register|admit|sign\s*up|apply)\b",
    r"\b(?:enrol+l?|register|sign\s*up|apply)\s+(?:now|today|here|online)\b",
    r"\b(?:admission|enrol+l?ment|registration)\s+(?:process|procedure|steps|link|form|portal|instructions?|details?)\b",
    r"\b(?:payment|signup|sign-up|join)\s+link\b",
    r"\bwhere\s+(?:do\s+i|to|can\s+i)\s+(?:enrol+l?|register|apply|pay|sign\s*up)\b",
    r"\bplease\s+(?:enrol+l?|register|admit)\b",
    r"\bep+adi\s+(?:serk?|join|register)\w*\b",
    r"\b(?:link|form|process)\s+(?:anup+unga|kudu|sollunga|venum)\b",
    r"எப்படி\s*(?:சேர்|பதிவு)|சேர்க்கும்\s*முறை|பதிவு\s*இணைப்பு|விண்ணப்பம்",
]

_SINGULAR_CHILD_PATTERNS = [
    r"\bmy\s+(?:daughter|son|kid|child|boy|girl)\b",
    r"\b(?:she|he)\s+wants?\s+to\s+join\b",
    r"\b(?:enn?oda|en)\s+(?:ponn?a|ponn?uku|paiy+an|paiy+anuku|magal|magan|kulandhai|kolandhai)\b",
    r"என்\s*(?:மகள்|மகன்|குழந்தை)",
]

_PLURAL_CHILD_HINTS = re.compile(
    r"\b(?:children|kids|daughters|sons|boys|girls|both|siblings|twins|kulandhaigal|kolandhaigal)\b|குழந்தைகள்",
    re.IGNORECASE,
)

_NUM_WORD_ALT = "|".join(re.escape(w) for w in sorted(NUMBER_WORDS.keys(), key=len, reverse=True))
_NUM_TOK = rf"(?:\d{{1,2}}|{_NUM_WORD_ALT})"

_YES_MENTOR = re.compile(
    r"\b(?:yes|yeah|yep|yup|sure|definitely|interested|please|want\s+mentor|with\s+mentor|need\s+mentor|"
    r"mentor\s+venum|mentorship\s+venum|aam|aama|ama|ok|okay)\b|ஆமாம்|ஆம்|வேண்டும்|வேணும்",
    re.IGNORECASE,
)
_NO_MENTOR = re.compile(
    r"\b(?:no|nope|not\s+interested|don'?t\s+need|do\s+not\s+need|without\s+mentor|skip\s+mentor|"
    r"no\s+mentor|no\s+thanks|not\s+required|vendam|venam|illa|illai|thevai\s*illa)\b|வேண்டாம்|இல்லை|தேவையில்லை",
    re.IGNORECASE,
)
_MENTOR_WORD = re.compile(r"\b(?:mentor|mentorship|guidance|coaching|vazhikaatti)\b|வழிகாட்டி|மெண்டர்", re.IGNORECASE)


def _to_int(tok: str) -> int | None:
    cleaned = tok.strip().lower()
    if cleaned.isdigit():
        return int(cleaned)
    return NUMBER_WORDS.get(cleaned)


def is_enrollment_intent(text: str) -> bool:
    """Detect interest in enrolling a child or choosing the right learning plan."""
    lowered = text.lower()
    return any(re.search(pat, lowered, re.IGNORECASE) for pat in _ENROLLMENT_PATTERNS)


def is_enrollment_action_request(text: str) -> bool:
    """Detect requests for actual enrollment steps, admission forms, or registration links."""
    lowered = text.lower()
    return any(re.search(pat, lowered, re.IGNORECASE) for pat in _ACTION_REQUEST_PATTERNS)


def extract_child_ages(text: str) -> list[int]:
    """Extract one or more child ages (digits or written words) from natural text."""
    lowered = text.lower()
    ages: list[int] = []

    # Handle paired ages like "8 and 11", "ages 7, 10 and 12", "eight and eleven"
    pair_matches = re.finditer(
        rf"\b({_NUM_TOK})\s*(?:,|and|&|மற்றும்)\s*({_NUM_TOK})(?:\s*(?:,|and|&|மற்றும்)\s*({_NUM_TOK}))?\b",
        lowered,
        re.IGNORECASE,
    )
    has_age_context = bool(
        re.search(r"\b(?:age|aged|ages|years?\s*old|yrs?|vayasu|vayadhu)\b|வயது", lowered)
    )
    for m in pair_matches:
        # Ignore pairs attached to "days"/"lessons"/"devices"
        tail = lowered[m.end() : m.end() + 18]
        if re.search(r"^\s*(?:days?|lessons?|classes?|devices?|naal|paadam|kids?|children)\b", tail):
            continue
        vals = [_to_int(g) for g in m.groups() if g]
        if vals and all(v is not None and 1 <= v <= 18 for v in vals):
            if has_age_context or not re.search(r"\b(?:days?|lessons?|classes?|devices?)\b", lowered):
                for v in vals:
                    if v is not None and v not in ages:
                        ages.append(v)

    if not ages:
        single_pats = [
            rf"(?:aged?|ages?\s*(?:is|are)?)\s*({_NUM_TOK})\b",
            rf"\b({_NUM_TOK})[\s-]*(?:years?\s*old|yrs?\s*old|year\s*old|vayasu|vayadhu|வயது)\b",
            rf"(?:vayasu|vayadhu|வயது)\s*({_NUM_TOK})\b",
        ]
        for pat in single_pats:
            for m in re.finditer(pat, lowered, re.IGNORECASE):
                val = _to_int(m.group(1))
                if val is not None and 1 <= val <= 18 and val not in ages:
                    ages.append(val)

    return ages


def extract_enrollment_updates(
    text: str,
    entities: ExtractedEntities,
    last_asked_slot: str | None = None,
) -> dict:
    """
    Extract enrollment slots without asking/storing PII.
    Uses last_asked_slot only to interpret terse replies ("Yes", "No", "2", "11").
    """
    lowered = text.lower().strip()
    updates: dict = {}

    # Number of children
    if entities.num_children is not None:
        updates["num_children"] = entities.num_children
    elif last_asked_slot == "num_children":
        m_only = re.search(rf"^\s*(?:only\s+|just\s+|about\s+)?({_NUM_TOK})\s*[!.,?]*\s*$", lowered)
        if m_only:
            val = _to_int(m_only.group(1))
            if val is not None and 1 <= val <= 20:
                updates["num_children"] = val
        elif re.search(r"\b(?:just\s+one|only\s+one|one\s+child|single|oru)\b", lowered):
            updates["num_children"] = 1
        elif re.search(r"\b(?:both|two|rendu)\b", lowered):
            updates["num_children"] = 2
        elif re.search(r"\b(?:three|moonu)\b", lowered):
            updates["num_children"] = 3
    elif not _PLURAL_CHILD_HINTS.search(lowered) and any(
        re.search(pat, lowered, re.IGNORECASE) for pat in _SINGULAR_CHILD_PATTERNS
    ):
        updates["num_children"] = 1

    # Child ages (when explicitly stated or directly answering age prompt)
    parsed_ages = extract_child_ages(text)
    if parsed_ages:
        updates["child_ages"] = parsed_ages
    elif last_asked_slot == "child_ages":
        m_age = re.search(rf"^\s*({_NUM_TOK})\s*[!.,?]*\s*$", lowered)
        if m_age:
            val = _to_int(m_age.group(1))
            if val is not None and 1 <= val <= 18:
                updates["child_ages"] = [val]
    elif entities.child_age is not None:
        updates["child_ages"] = [entities.child_age]

    # Mentorship preference
    has_mentor_mention = bool(_MENTOR_WORD.search(lowered))
    if has_mentor_mention:
        if re.search(r"\b(?:no\s+mentor(?:ship)?|without\s+mentor(?:ship)?|don'?t\s+(?:want|need)|not\s+interested|vendam|venam)\b|வேண்டாம்|வேண்டா", lowered):
            updates["wants_mentorship"] = False
        else:
            updates["wants_mentorship"] = True
    elif last_asked_slot == "mentorship":
        if _NO_MENTOR.search(lowered):
            updates["wants_mentorship"] = False
        elif _YES_MENTOR.search(lowered):
            updates["wants_mentorship"] = True

    # Preferred plan if stated
    if entities.plan_name is not None:
        updates["plan_preference"] = entities.plan_name

    # If user says "2 children" and we also inferred age count > num_children, keep larger carefully
    if "child_ages" in updates and "num_children" not in updates and len(updates["child_ages"]) > 1:
        updates["num_children"] = len(updates["child_ages"])

    return updates


@dataclass
class EnrollmentDecision:
    handled: bool = False
    status: str = "needs_info"  # "needs_info" | "answered"
    answer: str = ""
    next_slot: str | None = None  # "num_children" | "mentorship" | "child_ages" | None
    doc_ids: list[int] = field(default_factory=list)
    facts_summary: str = ""


def _parse_fee_facts(fees_doc: PolicyDocument) -> tuple[int, int, int]:
    """Read live plan prices & capacity directly from fees_november_2026.txt."""
    exp = re.search(r"Explorer plan costs ₹(\d+)", fees_doc.content)
    fam = re.search(r"Family plan costs ₹(\d+)", fees_doc.content)
    cap = re.search(r"up to (\d+) children", fees_doc.content)
    return (
        int(exp.group(1)) if exp else 499,
        int(fam.group(1)) if fam else 799,
        int(cap.group(1)) if cap else 3,
    )


def _parse_mentor_facts(mentor_doc: PolicyDocument) -> tuple[int, int, int]:
    """Read live mentorship eligibility rules directly from mentorship.txt."""
    ages = re.search(r"aged (\d+) to (\d+)", mentor_doc.content)
    mins = re.search(r"(\d+)-minute", mentor_doc.content)
    return (
        int(ages.group(1)) if ages else 10,
        int(ages.group(2)) if ages else 12,
        int(mins.group(1)) if mins else 30,
    )


def build_enrollment_response(
    num_children: int | None,
    child_ages: list[int],
    wants_mentorship: bool | None,
    plan_preference: str | None,
    action_requested: bool,
    language: str,
    fees_doc: PolicyDocument,
    mentor_doc: PolicyDocument,
) -> EnrollmentDecision:
    """
    Ask at most 1-2 natural follow-up questions for missing info, OR produce a
    concise, warm, policy-grounded plan recommendation strictly from Docs 1 & 4.
    """
    exp_price, fam_price, fam_cap = _parse_fee_facts(fees_doc)
    min_age, max_age, session_min = _parse_mentor_facts(mentor_doc)
    is_ta = language == "ta"

    # Optional honest note when parent asks for actual admission link/steps.
    action_note_en = (
        "Please note that enrollment instructions and registration links are not available in our provided policies, so I can only help you choose a suitable plan based on the policy details."
        if action_requested
        else ""
    )
    action_note_ta = (
        "குறிப்பு: சேர்க்கை வழிமுறைகளும் பதிவு இணைப்புகளும் வழங்கப்பட்ட கொள்கை ஆவணங்களில் இல்லை; எனவே கொள்கை விவரங்களின்படி பொருத்தமான திட்டத்தைத் தேர்ந்தெடுக்க மட்டுமே என்னால் உதவ முடியும்."
        if action_requested
        else ""
    )

    # Step 1: Collect number of children (if unknown) — optionally paired with mentorship interest.
    if num_children is None:
        if is_ta:
            parts = [action_note_ta] if action_note_ta else []
            parts.append(
                "உங்கள் குடும்பத்திற்குப் பொருத்தமான திட்டத்தைப் பரிந்துரைக்க உதவுகிறேன்! எத்தனை குழந்தைகளுக்குத் திட்டம் தேடுகிறீர்கள்? மேலும், வழிகாட்டி (mentorship) அமர்வில் ஆர்வம் உள்ளதா?"
            )
            return EnrollmentDecision(
                handled=True,
                status="needs_info",
                answer=" ".join(parts),
                next_slot="num_children",
                doc_ids=[fees_doc.document_id] if action_requested else [],
                facts_summary="Need number of children and mentorship interest.",
            )
        parts = [action_note_en] if action_note_en else []
        parts.append(
            "I'd be happy to help you find the right plan! How many children are you looking to include, and are you interested in mentorship sessions?"
        )
        return EnrollmentDecision(
            handled=True,
            status="needs_info",
            answer=" ".join(parts),
            next_slot="num_children",
            doc_ids=[fees_doc.document_id] if action_requested else [],
            facts_summary="Need number of children and mentorship interest.",
        )

    # Step 2: If num_children exceeds the Family plan capacity, answer honestly right away!
    if num_children > fam_cap and wants_mentorship is None and not action_requested:
        wants_mentorship = False

    # Step 3: Ask mentorship interest if unknown (single focused question — acknowledge new info!).
    if wants_mentorship is None and not action_requested:
        if is_ta:
            child_label = "ஒரு குழந்தைக்கு" if num_children == 1 else f"{num_children} குழந்தைகளுக்கு"
            age_note = f" (வயது {', '.join(map(str, child_ages))})" if child_ages else ""
            return EnrollmentDecision(
                handled=True,
                status="needs_info",
                answer=f"நன்றி! {child_label}{age_note} திட்டம் தேடுகிறீர்கள் என்பதைக் குறித்துக்கொண்டேன். மாதம் ஒரு முறை கிடைக்கும் வழிகாட்டி (mentorship) அமர்வில் ஆர்வம் உள்ளதா?",
                next_slot="mentorship",
                doc_ids=[],
                facts_summary=f"Collected num_children={num_children}, ages={child_ages}; ask mentorship interest.",
            )
        child_phrase = "1 child" if num_children == 1 else f"{num_children} children"
        age_note = (
            f" aged {', '.join(map(str, child_ages))}"
            if child_ages
            else ""
        )
        return EnrollmentDecision(
            handled=True,
            status="needs_info",
            answer=f"Got it — {child_phrase}{age_note}! Would you like mentorship sessions included as well?",
            next_slot="mentorship",
            doc_ids=[],
            facts_summary=f"Collected num_children={num_children}, ages={child_ages}; ask mentorship interest.",
        )

    # Step 3: If parent IS interested in mentorship and child age(s) aren't known yet, ask age!
    if wants_mentorship is True and len(child_ages) == 0:
        if is_ta:
            age_q = (
                "மிக நல்லது! வழிகாட்டி (mentorship) தகுதியைச் சரிபார்க்க, உங்கள் குழந்தையின் வயது என்ன?"
                if num_children == 1
                else "மிக நல்லது! வழிகாட்டி (mentorship) தகுதியைச் சரிபார்க்க, ஒவ்வொரு குழந்தையின் வயதையும் தெரிவிக்க முடியுமா?"
            )
            return EnrollmentDecision(
                handled=True,
                status="needs_info",
                answer=age_q,
                next_slot="child_ages",
                doc_ids=[],
                facts_summary="Parent wants mentorship; need child age(s) to check eligibility.",
            )
        age_q = (
            "Great! To check mentorship eligibility, how old is your child?"
            if num_children == 1
            else "Great! To check mentorship eligibility, how old is each child?"
        )
        return EnrollmentDecision(
            handled=True,
            status="needs_info",
            answer=age_q,
            next_slot="child_ages",
            doc_ids=[],
            facts_summary="Parent wants mentorship; need child age(s) to check eligibility.",
        )

    # Step 4: Deliver grounded, warm plan recommendation strictly from Docs 1 & 4!
    eligible_ages = [a for a in child_ages if min_age <= a <= max_age]
    ineligible_ages = [a for a in child_ages if a < min_age or a > max_age]
    doc_ids = [fees_doc.document_id]
    if wants_mentorship or child_ages:
        doc_ids.append(mentor_doc.document_id)

    lines: list[str] = []
    if is_ta:
        if action_note_ta:
            lines.append(action_note_ta)

        if num_children > fam_cap:
            lines.append(
                f"எங்களது தற்போதைய கொள்கையின்படி, **Family திட்டம்** அதிகபட்சம் **{fam_cap} குழந்தைகளுக்கு** மட்டுமே பொருந்தும் (மாதம் ₹{fam_price}). {num_children} குழந்தைகளுக்கான தனித் திட்டம் அல்லது தள்ளுபடி குறித்து வழங்கப்பட்ட ஆவணங்களில் தகவல் இல்லை."
            )
        elif num_children == 1:
            if wants_mentorship and eligible_ages:
                lines.append(
                    f"உங்கள் குழந்தைக்கு (வயது {eligible_ages[0]}) **Family திட்டம் (மாதம் ₹{fam_price})** பொருத்தமானது:"
                )
                lines.append(
                    f"- **Family திட்டம் (₹{fam_price}/மாதம்):** அதிகபட்சம் {fam_cap} குழந்தைகள் வரை சேர்க்கலாம், மேலும் {min_age} முதல் {max_age} வயதுள்ள குழந்தைகளுக்கு மாதம் ஒரு **{session_min} நிமிட வழிகாட்டி அமர்வு** கிடைக்கும்."
                )
                lines.append(
                    f"- **Explorer திட்டம் (₹{exp_price}/மாதம்):** ஒரு குழந்தைக்கு மட்டுமே; வழிகாட்டி அமர்வு இதில் குறிப்பிடப்படவில்லை."
                )
            elif wants_mentorship and ineligible_ages:
                lines.append(
                    f"வழிகாட்டி (mentorship) அமர்வு **Family திட்டத்தில்** **{min_age} முதல் {max_age} வயது** குழந்தைகளுக்கு மட்டுமே கிடைக்கும். வயது {ineligible_ages[0]} அந்த வரம்புக்கு வெளியே உள்ளதால், குறைந்த கட்டணத்தில் **Explorer திட்டம் (மாதம் ₹{exp_price}, ஒரு குழந்தை)** பொருத்தமானதாக இருக்கும்."
                )
            else:
                lines.append(
                    f"ஒரு குழந்தைக்கு **Explorer திட்டம்** மிகவும் பொருத்தமானது:\n- **Explorer திட்டம்:** மாதம் **₹{exp_price}** (1 குழந்தை)."
                )
                lines.append(
                    f"- எதிர்காலத்தில் கூடுதல் குழந்தைகள் சேர்க்க அல்லது ({min_age}–{max_age} வயதுள்ளவர்களுக்கு) வழிகாட்டி அமர்வு பெற **Family திட்டம் (₹{fam_price}/மாதம், {fam_cap} குழந்தைகள் வரை)** உள்ளது."
                )
        else:
            lines.append(
                f"**{num_children} குழந்தைகளுக்கு Family திட்டம்** பொருத்தமானது:\n- **Family திட்டம்:** மாதம் **₹{fam_price}** (அதிகபட்சம் {fam_cap} குழந்தைகள் வரை)."
            )
            if wants_mentorship:
                if eligible_ages:
                    e_str = ", ".join(map(str, eligible_ages))
                    lines.append(
                        f"- **வழிகாட்டி தகுதி:** வயது {e_str} தகுதிக்குள் உள்ளது ({min_age}–{max_age} வயது; மாதம் ஒரு {session_min} நிமிட அமர்வு)."
                    )
                if ineligible_ages:
                    i_str = ", ".join(map(str, ineligible_ages))
                    lines.append(
                        f"- **குறிப்பு:** வயது {i_str} வழிகாட்டி தகுதி வரம்புக்கு ({min_age}–{max_age}) வெளியே உள்ளது."
                    )

        return EnrollmentDecision(
            handled=True,
            status="answered",
            answer="\n\n".join(lines),
            next_slot=None,
            doc_ids=doc_ids,
            facts_summary="Generated Tamil policy-grounded recommendation.",
        )

    # English recommendation
    if action_note_en:
        lines.append(action_note_en)

    if num_children > fam_cap:
        lines.append(
            f"Based on our current policy, the **Family plan** covers up to **{fam_cap} children** for **₹{fam_price}/month**. Our provided policies do not list a single plan or discount for **{num_children} children**."
        )
        if wants_mentorship and child_ages:
            if eligible_ages:
                lines.append(
                    f"- **Mentorship eligibility:** Ages {', '.join(map(str, eligible_ages))} fall within the eligible **{min_age} to {max_age}** range on the Family plan (one {session_min}-minute session per month)."
                )
            if ineligible_ages:
                lines.append(
                    f"- Ages {', '.join(map(str, ineligible_ages))} are outside the **{min_age} to {max_age}** mentorship range."
                )
    elif num_children == 1:
        if wants_mentorship and eligible_ages:
            lines.append(
                f"For 1 child aged **{eligible_ages[0]}** who wants mentorship, the **Family plan** is the best fit:"
            )
            lines.append(
                f"- **Family plan (₹{fam_price}/month):** Covers up to {fam_cap} children and includes one **{session_min}-minute mentor session per month** for children aged **{min_age} to {max_age}**."
            )
            lines.append(
                f"- **Explorer plan (₹{exp_price}/month):** Covers 1 child at a lower price, though mentorship is only listed for the Family plan."
            )
        elif wants_mentorship and ineligible_ages:
            lines.append(
                f"Mentorship is available only for children aged **{min_age} to {max_age}** on the Family plan. Since your child is **{ineligible_ages[0]}**, they are not currently eligible for mentorship."
            )
            lines.append(
                f"- **Recommended plan:** **Explorer plan — ₹{exp_price}/month** for 1 child."
            )
        elif wants_mentorship is False:
            lines.append(
                f"For 1 child without mentorship, the **Explorer plan** is the best fit:\n"
                f"- **Explorer plan:** **₹{exp_price}/month** for 1 child."
            )
            if plan_preference == "Family":
                lines.append(
                    f"- If you still prefer the **Family plan**, it is **₹{fam_price}/month** and covers up to **{fam_cap} children**."
                )
        else:
            lines.append(
                f"Here are our current plans for 1 child:\n"
                f"- **Explorer plan:** **₹{exp_price}/month** for 1 child.\n"
                f"- **Family plan:** **₹{fam_price}/month** for up to {fam_cap} children (includes one {session_min}-minute mentor session/month for ages {min_age}–{max_age})."
            )
    else:
        lines.append(
            f"For **{num_children} children**, the **Family plan** is the right fit:\n"
            f"- **Family plan:** **₹{fam_price}/month** for up to **{fam_cap} children**."
        )
        if wants_mentorship:
            if eligible_ages:
                lines.append(
                    f"- **Mentorship eligible:** Age(s) **{', '.join(map(str, eligible_ages))}** qualify for one **{session_min}-minute mentor session per month** ({min_age}–{max_age} age range)."
                )
            if ineligible_ages:
                lines.append(
                    f"- **Not eligible for mentorship:** Age(s) **{', '.join(map(str, ineligible_ages))}** fall outside the **{min_age} to {max_age}** age range."
                )
        elif wants_mentorship is None:
            lines.append(
                f"- **Mentorship note:** Children aged **{min_age} to {max_age}** on the Family plan also receive one **{session_min}-minute mentor session per month**."
            )

    return EnrollmentDecision(
        handled=True,
        status="answered",
        answer="\n\n".join(lines),
        next_slot=None,
        doc_ids=doc_ids,
        facts_summary="Generated English policy-grounded recommendation.",
    )
