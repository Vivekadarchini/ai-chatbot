"""
Runtime loader & inference wrapper for the fine-tuned multilingual intent classifier.

Loads trained weights from `models/intent_classifier/` once per process (singleton cache).
Provides calibrated multi-label probabilities across all 14 domain intents.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_MODEL_DIR = ROOT_DIR / "models" / "intent_classifier"

# Mapping from predicted intent categories to policy document topics.
INTENT_TO_TOPIC: dict[str, str] = {
    "CURRENT_PRICING": "fees",
    "HISTORICAL_PRICING": "fees",
    "FAMILY_PLAN": "fees",
    "EXPLORER_PLAN": "fees",
    "REFUND_POLICY": "refunds",
    "REFUND_ELIGIBILITY": "refunds",
    "CANCELLATION": "refunds",
    "MENTORSHIP_ELIGIBILITY": "mentorship",
    "MENTORSHIP_DURATION": "mentorship",
    "DEVICE_SUPPORT": "devices",
    "OFFLINE_DOWNLOAD": "devices",
}


@dataclass
class IntentPrediction:
    available: bool = False
    primary_intent: str | None = None
    active_intents: list[str] = field(default_factory=list)
    probabilities: dict[str, float] = field(default_factory=dict)
    topic_scores: dict[str, float] = field(default_factory=dict)

    @property
    def is_historical(self) -> bool:
        return self.probabilities.get("HISTORICAL_PRICING", 0.0) >= 0.72

    @property
    def is_injection(self) -> bool:
        return self.probabilities.get("PROMPT_INJECTION", 0.0) >= 0.55

    @property
    def is_out_of_scope(self) -> bool:
        return self.primary_intent in {"OUT_OF_SCOPE", "UNKNOWN_INFORMATION"} and max(
            self.topic_scores.values(), default=0.0
        ) < 0.35


class FineTunedIntentClassifier:
    """Lazy-loaded PyTorch runtime for our fine-tuned MiniLM intent classifier."""

    def __init__(self, model_dir: Path = DEFAULT_MODEL_DIR) -> None:
        self.model_dir = model_dir
        self.available = False
        self.labels: list[str] = []
        self.threshold: float = 0.5
        self.max_length: int = 96
        self._tokenizer = None
        self._model = None
        self._load()

    def _load(self) -> None:
        config_path = self.model_dir / "config.json"
        weights_path = self.model_dir / "trainable_weights.pt"
        if not config_path.exists() or not weights_path.exists():
            logger.info("No fine-tuned intent classifier found at %s; skipping.", self.model_dir)
            return

        try:
            import sys
            import torch
            from transformers import AutoTokenizer

            training_dir = str(ROOT_DIR / "training")
            if training_dir not in sys.path:
                sys.path.insert(0, training_dir)
            from train_model import MultilingualIntentClassifier

            config = json.loads(config_path.read_text(encoding="utf-8"))
            self.labels = config["labels"]
            self.threshold = float(config.get("threshold", 0.5))
            self.max_length = int(config.get("max_length", 96))
            base_model = config["base_model"]

            self._tokenizer = AutoTokenizer.from_pretrained(base_model)
            model = MultilingualIntentClassifier(
                base_model_name=base_model,
                num_labels=len(self.labels),
                dropout=float(config.get("dropout", 0.25)),
            )
            state = torch.load(weights_path, map_location="cpu", weights_only=True)
            model.load_state_dict(state, strict=False)
            model.eval()
            self._model = model
            self.available = True
            logger.info(
                "Loaded fine-tuned intent classifier (%d intents, threshold=%.2f).",
                len(self.labels),
                self.threshold,
            )
        except Exception as exc:
            logger.warning("Could not load fine-tuned intent classifier (%s).", exc)
            self.available = False

    def predict(self, text: str) -> IntentPrediction:
        if not self.available or self._model is None or self._tokenizer is None:
            return IntentPrediction(available=False)

        import torch

        encoded = self._tokenizer(
            [text],
            padding=True,
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt",
        )
        with torch.no_grad():
            probs_arr = torch.sigmoid(
                self._model(encoded["input_ids"], encoded["attention_mask"])
            )[0].numpy()

        probabilities = {
            lbl: round(float(probs_arr[i]), 4) for i, lbl in enumerate(self.labels)
        }
        active = [
            lbl for lbl, p in sorted(probabilities.items(), key=lambda x: -x[1])
            if p >= self.threshold
        ]
        primary = self.labels[int(np.argmax(probs_arr))]
        if not active:
            active = [primary]

        topic_scores: dict[str, float] = {}
        for intent_name, prob in probabilities.items():
            topic = INTENT_TO_TOPIC.get(intent_name)
            if topic:
                topic_scores[topic] = max(topic_scores.get(topic, 0.0), prob)

        return IntentPrediction(
            available=True,
            primary_intent=primary,
            active_intents=active,
            probabilities=probabilities,
            topic_scores=topic_scores,
        )
