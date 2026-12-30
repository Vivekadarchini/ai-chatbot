"""
Structured per-conversation contextual memory (isolated strictly per conversation_id).

Tracks active policy topic, extracted entities (with correction support), and turn
count. Never mixes state across separate conversations and never overrides policy facts.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Lock

from app.entity_extractor import ExtractedEntities, extract_entities, merge_entities


@dataclass
class ConversationState:
    active_topic: str | None = None
    last_intent: str | None = None
    entities: ExtractedEntities = field(default_factory=ExtractedEntities)
    turn_count: int = 0
    # Conversational enrollment requirement-gathering state (zero PII stored).
    enrollment_active: bool = False
    enrollment_num_children: int | None = None
    enrollment_child_ages: list[int] = field(default_factory=list)
    enrollment_wants_mentorship: bool | None = None
    enrollment_plan_pref: str | None = None
    enrollment_last_slot: str | None = None
    recommended_plan: str | None = None
    recommended_price: int | None = None


class ContextMemoryStore:
    """In-memory bounded LRU store keyed strictly by conversation_id."""

    def __init__(self, max_conversations: int = 200) -> None:
        self._max = max_conversations
        self._store: OrderedDict[str, ConversationState] = OrderedDict()
        self._lock = Lock()

    def _get_or_create(self, conversation_id: str) -> ConversationState:
        with self._lock:
            state = self._store.get(conversation_id)
            if state is None:
                state = ConversationState()
                self._store[conversation_id] = state
                while len(self._store) > self._max:
                    self._store.popitem(last=False)
            else:
                self._store.move_to_end(conversation_id)
            return state

    def hydrate_from_history(self, history: list[dict] | None) -> ConversationState:
        """
        Build an isolated state solely from caller-provided conversation turns.
        Ensures full multi-turn refund, correction, and enrollment memory even across
        stateless serverless cold starts (where in-memory LRU cache is empty).
        """
        state = ConversationState()
        if not history:
            return state
        from app.enrollment_advisor import (
            extract_enrollment_updates,
            is_enrollment_intent,
        )

        last_slot: str | None = None
        for turn in history:
            role = turn.get("role")
            text = str(turn.get("content", "")).strip()
            if not text:
                continue
            low = text.lower()
            if role == "assistant":
                # Detect which follow-up slot the assistant previously asked for.
                if "how many children" in low or "எத்தனை குழந்தை" in low:
                    last_slot = "num_children"
                elif "mentorship" in low or "வழிகாட்டி" in low:
                    if "how old" in low or "age" in low or "வயது" in low:
                        last_slot = "child_ages"
                    else:
                        last_slot = "mentorship"
                elif "family plan" in low and "₹799" in text:
                    state.recommended_plan = "Family"
                    state.recommended_price = 799
                    state.active_topic = "fees"
                elif "explorer plan" in low and "₹499" in text:
                    state.recommended_plan = "Explorer"
                    state.recommended_price = 499
                    state.active_topic = "fees"
                continue

            if role != "user":
                continue
            turn_entities = extract_entities(text)
            state.entities = merge_entities(state.entities, turn_entities)
            if is_enrollment_intent(text) or state.enrollment_active:
                state.enrollment_active = True
                updates = extract_enrollment_updates(text, turn_entities, last_asked_slot=last_slot)
                if "num_children" in updates:
                    state.enrollment_num_children = updates["num_children"]
                if "child_ages" in updates:
                    state.enrollment_child_ages = list(updates["child_ages"])
                if "wants_mentorship" in updates:
                    state.enrollment_wants_mentorship = updates["wants_mentorship"]
                if "plan_preference" in updates:
                    state.enrollment_plan_pref = updates["plan_preference"]
            state.enrollment_last_slot = last_slot
            state.turn_count += 1
        return state

    def get_state(
        self,
        conversation_id: str | None,
        history: list[dict] | None = None,
    ) -> ConversationState:
        if conversation_id:
            state = self._get_or_create(conversation_id)
            # If server restarted mid-conversation, hydrate gracefully from browser history.
            if state.turn_count == 0 and history:
                hydrated = self.hydrate_from_history(history)
                state.entities = hydrated.entities
                state.turn_count = hydrated.turn_count
            return state
        return self.hydrate_from_history(history)

    def update_enrollment(
        self,
        conversation_id: str | None,
        state: ConversationState,
        updates: dict,
        next_slot: str | None,
        active: bool = True,
    ) -> ConversationState:
        state.enrollment_active = active
        if "num_children" in updates:
            state.enrollment_num_children = updates["num_children"]
        if "child_ages" in updates:
            state.enrollment_child_ages = list(updates["child_ages"])
        if "wants_mentorship" in updates:
            state.enrollment_wants_mentorship = updates["wants_mentorship"]
        if "plan_preference" in updates:
            state.enrollment_plan_pref = updates["plan_preference"]
        state.enrollment_last_slot = next_slot
        state.turn_count += 1
        if conversation_id:
            with self._lock:
                self._store[conversation_id] = state
                self._store.move_to_end(conversation_id)
        return state

    def update(
        self,
        conversation_id: str | None,
        state: ConversationState,
        new_entities: ExtractedEntities,
        active_topic: str | None,
        primary_intent: str | None,
    ) -> ConversationState:
        state.entities = merge_entities(state.entities, new_entities)
        if active_topic:
            state.active_topic = active_topic
        if primary_intent:
            state.last_intent = primary_intent
        state.turn_count += 1
        if conversation_id:
            with self._lock:
                self._store[conversation_id] = state
                self._store.move_to_end(conversation_id)
        return state
