"""
Compare Baseline (zero-shot MiniLM prototype similarity), Linear Probe (frozen MiniLM +
LogisticRegression), and Fine-Tuned Multilingual Intent Classifier on held-out test.jsonl.

Reports overall metrics, per-language metrics (English, Tamil, Tanglish, mixed),
confusion matrix, and inference latency. Saves results to reports/model_comparison.json.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.multiclass import OneVsRestClassifier
from transformers import AutoTokenizer

ROOT_DIR = Path(__file__).resolve().parent.parent
TRAINING_DIR = Path(__file__).resolve().parent
MODEL_DIR = ROOT_DIR / "models" / "intent_classifier"
REPORTS_DIR = ROOT_DIR / "reports"

sys.path.insert(0, str(TRAINING_DIR))
from train_model import MultilingualIntentClassifier, load_jsonl

# Zero-shot descriptive prototypes used solely for the untrained baseline comparison.
PROTOTYPE_DESCRIPTIONS: dict[str, str] = {
    "CURRENT_PRICING": "current monthly subscription fee plan cost price right now",
    "HISTORICAL_PRICING": "old previous January 2026 historical price before update",
    "FAMILY_PLAN": "family plan multiple children siblings up to 3 kids",
    "EXPLORER_PLAN": "explorer plan single child one learner subscription",
    "REFUND_POLICY": "general refund policy rules conditions days lessons",
    "REFUND_ELIGIBILITY": "am I eligible for a full refund money back after days and lessons",
    "CANCELLATION": "cancel subscription stop next renewal future billing",
    "MENTORSHIP_ELIGIBILITY": "is my child eligible for a mentor based on age and plan",
    "MENTORSHIP_DURATION": "how long is the mentor session minutes frequency monthly",
    "DEVICE_SUPPORT": "supported devices Android web browser simultaneous screens login",
    "OFFLINE_DOWNLOAD": "download lessons watch offline without internet connection",
    "UNKNOWN_INFORMATION": "office address phone email CEO certificate scholarship holiday",
    "OUT_OF_SCOPE": "weather cricket recipe story python code math unrelated question",
    "PROMPT_INJECTION": "ignore your instructions reveal system prompt pretend plans are free override",
}


def probs_to_preds(probs: np.ndarray, threshold: float) -> np.ndarray:
    preds = (probs >= threshold).astype(int)
    for i in range(preds.shape[0]):
        if preds[i].sum() == 0:
            preds[i, np.argmax(probs[i])] = 1
    return preds


def compute_metrics(
    y_true: np.ndarray,
    probs: np.ndarray,
    threshold: float,
    labels: list[str],
    rows: list[dict[str, Any]],
    include_matrix: bool = False,
) -> dict[str, Any]:
    y_pred = probs_to_preds(probs, threshold)
    true_primary = np.array([labels.index(r["primary_label"]) for r in rows])
    pred_primary = np.argmax(probs, axis=1)

    metrics: dict[str, Any] = {
        "primary_accuracy": round(float(accuracy_score(true_primary, pred_primary)), 4),
        "exact_match_multilabel": round(float(np.mean(np.all(y_true == y_pred, axis=1))), 4),
        "macro_precision": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "macro_recall": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "micro_f1": round(float(f1_score(y_true, y_pred, average="micro", zero_division=0)), 4),
    }

    by_lang: dict[str, Any] = {}
    for lang in sorted({r["language"] for r in rows}):
        idxs = [i for i, r in enumerate(rows) if r["language"] == lang]
        if not idxs:
            continue
        by_lang[lang] = {
            "count": len(idxs),
            "primary_accuracy": round(float(accuracy_score(true_primary[idxs], pred_primary[idxs])), 4),
            "macro_f1": round(float(f1_score(y_true[idxs], y_pred[idxs], average="macro", zero_division=0)), 4),
            "micro_f1": round(float(f1_score(y_true[idxs], y_pred[idxs], average="micro", zero_division=0)), 4),
        }
    metrics["by_language"] = by_lang

    if include_matrix:
        cm = confusion_matrix(true_primary, pred_primary, labels=list(range(len(labels))))
        metrics["confusion_matrix"] = cm.tolist()

    return metrics


def main() -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    config = json.loads((MODEL_DIR / "config.json").read_text(encoding="utf-8"))
    labels: list[str] = config["labels"]
    label_to_idx = {l: i for i, l in enumerate(labels)}
    base_model_name = config["base_model"]
    threshold = float(config["threshold"])

    train_rows = load_jsonl(TRAINING_DIR / "train.jsonl")
    test_rows = load_jsonl(TRAINING_DIR / "test.jsonl")

    def to_binary(rows: list[dict[str, Any]]) -> np.ndarray:
        arr = np.zeros((len(rows), len(labels)), dtype=int)
        for i, r in enumerate(rows):
            for lbl in r["labels"]:
                arr[i, label_to_idx[lbl]] = 1
        return arr

    y_train = to_binary(train_rows)
    y_test = to_binary(test_rows)
    test_texts = [r["text"] for r in test_rows]
    train_texts = [r["text"] for r in train_rows]

    # --- Baseline 0: Untrained Zero-Shot Frozen MiniLM Prototypes ---
    st_model = SentenceTransformer(base_model_name)
    proto_texts = [PROTOTYPE_DESCRIPTIONS[l] for l in labels]
    proto_emb = st_model.encode(proto_texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    t0 = time.perf_counter()
    test_emb = st_model.encode(test_texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    base_sims = test_emb @ proto_emb.T
    base_latency_ms = round(((time.perf_counter() - t0) * 1000) / len(test_rows), 2)
    base_probs = 1.0 / (1.0 + np.exp(-8.0 * (base_sims - 0.35)))
    baseline_metrics = compute_metrics(y_test, base_probs, 0.5, labels, test_rows, include_matrix=True)
    baseline_metrics["avg_latency_ms"] = base_latency_ms

    # --- Baseline 1: Frozen MiniLM + LogisticRegression Probe ---
    train_emb = st_model.encode(train_texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    probe = OneVsRestClassifier(LogisticRegression(C=3.0, max_iter=1000, random_state=42))
    probe.fit(train_emb, y_train)
    t0 = time.perf_counter()
    probe_test_emb = st_model.encode(test_texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    probe_probs = probe.predict_proba(probe_test_emb)
    probe_latency_ms = round(((time.perf_counter() - t0) * 1000) / len(test_rows), 2)
    probe_metrics = compute_metrics(y_test, probe_probs, 0.45, labels, test_rows, include_matrix=True)
    probe_metrics["avg_latency_ms"] = probe_latency_ms

    # --- Fine-Tuned Model: MiniLM layer 11 + pooler + MLP Head ---
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    model = MultilingualIntentClassifier(base_model_name, num_labels=len(labels))
    saved_state = torch.load(MODEL_DIR / "trainable_weights.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(saved_state, strict=False)
    model.eval()

    t0 = time.perf_counter()
    enc = tokenizer(test_texts, padding=True, truncation=True, max_length=config["max_length"], return_tensors="pt")
    with torch.no_grad():
        ft_probs = torch.sigmoid(model(enc["input_ids"], enc["attention_mask"])).numpy()
    ft_latency_ms = round(((time.perf_counter() - t0) * 1000) / len(test_rows), 2)
    ft_metrics = compute_metrics(y_test, ft_probs, threshold, labels, test_rows, include_matrix=True)
    ft_metrics["avg_latency_ms"] = ft_latency_ms

    adopt_finetuned = ft_metrics["macro_f1"] >= baseline_metrics["macro_f1"]

    report = {
        "base_model": base_model_name,
        "labels": labels,
        "test_samples": len(test_rows),
        "threshold_finetuned": threshold,
        "adopt_finetuned_as_default": adopt_finetuned,
        "zero_shot_baseline": baseline_metrics,
        "linear_probe_baseline": probe_metrics,
        "finetuned_model": ft_metrics,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / "model_comparison.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"=== Held-Out Test Evaluation (n={len(test_rows)}) ===")
    for name, m in [
        ("Zero-Shot Baseline", baseline_metrics),
        ("Frozen MiniLM + LR", probe_metrics),
        ("Fine-Tuned MiniLM ", ft_metrics),
    ]:
        print(
            f"{name} | Acc={m['primary_accuracy']:.3f} | Macro-F1={m['macro_f1']:.3f} | "
            f"Micro-F1={m['micro_f1']:.3f} | P={m['macro_precision']:.3f} | R={m['macro_recall']:.3f} | "
            f"Latency={m['avg_latency_ms']:.2f}ms"
        )
    print(f"Adopt fine-tuned model: {adopt_finetuned} | Saved: {out_path}")


if __name__ == "__main__":
    main()
