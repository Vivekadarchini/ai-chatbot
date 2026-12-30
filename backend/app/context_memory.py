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
        """Build a temporary isolated state solely from caller-provided user turns."""
        state = ConversationState()
        if not history:
            return state
        for turn in history:
            if turn.get("role") != "user":
                continue
            text = str(turn.get("content", "")).strip()
            if not text:
                continue
            turn_entities = extract_entities(text)
            state.entities = merge_entities(state.entities, turn_entities)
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
