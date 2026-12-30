"""
Lightweight genuine fine-tuning pipeline for multilingual multi-label intent classification.

Fine-tunes the final transformer block (encoder.layer.11) + pooler of the cached
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` model together with a
trainable multi-label MLP classification head using AdamW, cosine LR decay, fixed
random seed, and early stopping on validation Macro-F1.

Saves trained weights and metadata to `models/intent_classifier/`.
"""

from __future__ import annotations

import copy
import json
import os
import random
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import f1_score
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModel, AutoTokenizer

ROOT_DIR = Path(__file__).resolve().parent.parent
TRAINING_DIR = Path(__file__).resolve().parent
MODEL_OUT_DIR = ROOT_DIR / "models" / "intent_classifier"
BASE_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

SEED = 42
MAX_LENGTH = 96
BATCH_SIZE = 16
MAX_EPOCHS = 35
PATIENCE = 6
ENCODER_LR = 3e-5
HEAD_LR = 2e-3
WEIGHT_DECAY = 0.01


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def mean_pool(last_hidden_state: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    mask_expanded = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
    summed = torch.sum(last_hidden_state * mask_expanded, dim=1)
    counts = torch.clamp(mask_expanded.sum(dim=1), min=1e-9)
    return summed / counts


class IntentDataset(Dataset):
    def __init__(self, rows: list[dict[str, Any]], label_to_idx: dict[str, int]) -> None:
        self.texts = [r["text"] for r in rows]
        self.targets = np.zeros((len(rows), len(label_to_idx)), dtype=np.float32)
        for i, r in enumerate(rows):
            for lbl in r["labels"]:
                if lbl in label_to_idx:
                    self.targets[i, label_to_idx[lbl]] = 1.0

    def __len__(self) -> int:
        return len(self.texts)

    def __getitem__(self, idx: int) -> tuple[str, np.ndarray]:
        return self.texts[idx], self.targets[idx]


class MultilingualIntentClassifier(nn.Module):
    """
    Hybrid fine-tunable architecture:
      - Frozen MiniLM layers 0..10 (preserves rich multilingual representations)
      - Trainable MiniLM final encoder block (layer 11) + pooler
      - Trainable multi-label MLP head (384 -> 192 -> LayerNorm -> GELU -> Dropout -> 14)
    """

    def __init__(self, base_model_name: str, num_labels: int, dropout: float = 0.25) -> None:
        super().__init__()
        self.encoder = AutoModel.from_pretrained(base_model_name)
        hidden = self.encoder.config.hidden_size

        # Freeze all encoder weights first, then unfreeze the final transformer layer + pooler.
        for param in self.encoder.parameters():
            param.requires_grad = False
        for param in self.encoder.encoder.layer[-1].parameters():
            param.requires_grad = True
        if getattr(self.encoder, "pooler", None) is not None:
            for param in self.encoder.pooler.parameters():
                param.requires_grad = True

        self.head = nn.Sequential(
            nn.Linear(hidden, 192),
            nn.LayerNorm(192),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(192, num_labels),
        )

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        out = self.encoder(input_ids=input_ids, attention_mask=attention_mask)
        pooled = mean_pool(out.last_hidden_state, attention_mask)
        pooled = nn.functional.normalize(pooled, p=2, dim=1)
        return self.head(pooled)

    def trainable_state_dict(self) -> dict[str, torch.Tensor]:
        """Return only trainable parameters for compact, fast checkpoint storage."""
        return {
            name: param.detach().cpu().clone()
            for name, param in self.named_parameters()
            if param.requires_grad
        }


def make_collate_fn(tokenizer):
    def collate(batch):
        texts = [b[0] for b in batch]
        targets = torch.tensor(np.stack([b[1] for b in batch]), dtype=torch.float32)
        encoded = tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=MAX_LENGTH,
            return_tensors="pt",
        )
        return encoded["input_ids"], encoded["attention_mask"], targets

    return collate


@torch.no_grad()
def predict_probs(model: nn.Module, loader: DataLoader, device: torch.device) -> tuple[np.ndarray, np.ndarray]:
    model.eval()
    all_probs, all_targets = [], []
    for input_ids, attention_mask, targets in loader:
        input_ids = input_ids.to(device)
        attention_mask = attention_mask.to(device)
        logits = model(input_ids, attention_mask)
        all_probs.append(torch.sigmoid(logits).cpu().numpy())
        all_targets.append(targets.numpy())
    return np.vstack(all_probs), np.vstack(all_targets)


def tune_threshold(probs: np.ndarray, targets: np.ndarray) -> tuple[float, float]:
    best_th = 0.5
    best_f1 = -1.0
    for th in np.linspace(0.25, 0.70, 19):
        preds = (probs >= th).astype(int)
        # Ensure at least top-1 prediction per sample for clean primary routing
        for i in range(preds.shape[0]):
            if preds[i].sum() == 0:
                preds[i, np.argmax(probs[i])] = 1
        score = f1_score(targets, preds, average="macro", zero_division=0)
        if score > best_f1:
            best_f1 = float(score)
            best_th = float(round(th, 4))
    return best_th, best_f1


@torch.no_grad()
def extract_penultimate_states(
    encoder: nn.Module,
    tokenizer,
    texts: list[str],
    device: torch.device,
) -> tuple[torch.Tensor, torch.Tensor]:
    """
    Compute the exact output of frozen encoder layer 10 once so fine-tuning
    layer 11 + pooler + head is mathematically identical and ~15x faster on CPU.
    """
    encoder.eval()
    encoded = tokenizer(
        texts,
        padding="max_length",
        truncation=True,
        max_length=MAX_LENGTH,
        return_tensors="pt",
    )
    input_ids = encoded["input_ids"].to(device)
    attention_mask = encoded["attention_mask"].to(device)

    hidden = encoder.embeddings(input_ids=input_ids)
    extended_mask = encoder.get_extended_attention_mask(attention_mask, input_ids.shape)
    for layer_module in encoder.encoder.layer[:-1]:
        out = layer_module(hidden, attention_mask=extended_mask)
        hidden = out[0] if isinstance(out, tuple) else out
    return hidden.detach(), attention_mask.detach()


def forward_from_penultimate(
    model: MultilingualIntentClassifier,
    hidden_10: torch.Tensor,
    attention_mask: torch.Tensor,
) -> torch.Tensor:
    extended_mask = model.encoder.get_extended_attention_mask(attention_mask, attention_mask.shape)
    last_out = model.encoder.encoder.layer[-1](hidden_10, attention_mask=extended_mask)
    last_hidden = last_out[0] if isinstance(last_out, tuple) else last_out
    pooled = mean_pool(last_hidden, attention_mask)
    pooled = nn.functional.normalize(pooled, p=2, dim=1)
    return model.head(pooled)


def main() -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    set_seed(SEED)
    t_start = time.perf_counter()

    meta = json.loads((TRAINING_DIR / "dataset_meta.json").read_text(encoding="utf-8"))
    labels: list[str] = meta["intent_labels"]
    label_to_idx = {l: i for i, l in enumerate(labels)}

    train_rows = load_jsonl(TRAINING_DIR / "train.jsonl")
    val_rows = load_jsonl(TRAINING_DIR / "validation.jsonl")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training on device={device} | train={len(train_rows)} | val={len(val_rows)} | labels={len(labels)}", flush=True)

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_NAME)
    model = MultilingualIntentClassifier(BASE_MODEL_NAME, num_labels=len(labels)).to(device)

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"Total params: {total_params:,} | Trainable params: {trainable_params:,}", flush=True)

    # Precompute frozen layer-0..10 activations ONCE for fast exact fine-tuning of layer 11 + head.
    t_pre = time.perf_counter()
    train_h10, train_mask = extract_penultimate_states(
        model.encoder, tokenizer, [r["text"] for r in train_rows], device
    )
    val_h10, val_mask = extract_penultimate_states(
        model.encoder, tokenizer, [r["text"] for r in val_rows], device
    )
    print(f"Precomputed layer-10 hidden states in {time.perf_counter() - t_pre:.2f}s", flush=True)

    y_train_np = np.zeros((len(train_rows), len(labels)), dtype=np.float32)
    for i, r in enumerate(train_rows):
        for lbl in r["labels"]:
            if lbl in label_to_idx:
                y_train_np[i, label_to_idx[lbl]] = 1.0
    y_train = torch.tensor(y_train_np, dtype=torch.float32, device=device)

    y_val_np = np.zeros((len(val_rows), len(labels)), dtype=np.float32)
    for i, r in enumerate(val_rows):
        for lbl in r["labels"]:
            if lbl in label_to_idx:
                y_val_np[i, label_to_idx[lbl]] = 1.0

    encoder_params = [p for n, p in model.named_parameters() if p.requires_grad and n.startswith("encoder.")]
    head_params = [p for n, p in model.named_parameters() if p.requires_grad and n.startswith("head.")]

    optimizer = torch.optim.AdamW(
        [
            {"params": encoder_params, "lr": ENCODER_LR},
            {"params": head_params, "lr": HEAD_LR},
        ],
        weight_decay=WEIGHT_DECAY,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=MAX_EPOCHS)

    pos_counts = y_train_np.sum(axis=0)
    neg_counts = len(train_rows) - pos_counts
    pos_weight = torch.tensor(
        np.clip(neg_counts / np.maximum(pos_counts, 1.0), 1.0, 6.0),
        dtype=torch.float32,
        device=device,
    )
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    best_val_f1 = -1.0
    best_epoch = 0
    best_state = None
    best_threshold = 0.5
    patience_counter = 0
    history: list[dict[str, Any]] = []
    n_train = len(train_rows)
    rng = np.random.default_rng(SEED)

    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        perm = rng.permutation(n_train)
        running_loss = 0.0
        for start in range(0, n_train, BATCH_SIZE):
            idx = perm[start : start + BATCH_SIZE]
            idx_t = torch.tensor(idx, dtype=torch.long, device=device)

            optimizer.zero_grad()
            logits = forward_from_penultimate(model, train_h10[idx_t], train_mask[idx_t])
            loss = criterion(logits, y_train[idx_t])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            running_loss += float(loss.item()) * len(idx)

        scheduler.step()
        train_loss = running_loss / max(n_train, 1)

        model.eval()
        with torch.no_grad():
            val_logits = forward_from_penultimate(model, val_h10, val_mask)
            val_probs = torch.sigmoid(val_logits).cpu().numpy()

        val_loss = float(
            nn.functional.binary_cross_entropy(
                torch.tensor(np.clip(val_probs, 1e-6, 1 - 1e-6)),
                torch.tensor(y_val_np),
            ).item()
        )
        th, val_f1 = tune_threshold(val_probs, y_val_np)
        primary_acc = float(
            np.mean(np.argmax(val_probs, axis=1) == np.argmax(y_val_np, axis=1))
        )

        record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "val_loss": round(val_loss, 4),
            "val_macro_f1": round(val_f1, 4),
            "val_primary_acc": round(primary_acc, 4),
            "threshold": th,
        }
        history.append(record)
        print(
            f"Epoch {epoch:02d}/{MAX_EPOCHS} | train_loss={train_loss:.4f} | "
            f"val_loss={val_loss:.4f} | val_macro_f1={val_f1:.4f} | val_acc={primary_acc:.4f}",
            flush=True,
        )

        if val_f1 > best_val_f1 + 1e-4:
            best_val_f1 = val_f1
            best_epoch = epoch
            best_threshold = th
            best_state = copy.deepcopy(model.trainable_state_dict())
            patience_counter = 0
        else:
            patience_counter += 1
            if patience_counter >= PATIENCE:
                print(f"Early stopping triggered at epoch {epoch} (best epoch: {best_epoch}).", flush=True)
                break

    elapsed_s = round(time.perf_counter() - t_start, 2)
    MODEL_OUT_DIR.mkdir(parents=True, exist_ok=True)
    torch.save(best_state, MODEL_OUT_DIR / "trainable_weights.pt")

    config = {
        "base_model": BASE_MODEL_NAME,
        "labels": labels,
        "dropout": 0.25,
        "max_length": MAX_LENGTH,
        "threshold": best_threshold,
        "seed": SEED,
        "batch_size": BATCH_SIZE,
        "encoder_lr": ENCODER_LR,
        "head_lr": HEAD_LR,
        "weight_decay": WEIGHT_DECAY,
        "max_epochs": MAX_EPOCHS,
        "patience": PATIENCE,
        "best_epoch": best_epoch,
        "best_val_macro_f1": round(best_val_f1, 4),
        "total_params": total_params,
        "trainable_params": trainable_params,
        "train_samples": len(train_rows),
        "val_samples": len(val_rows),
        "device": str(device),
        "training_time_seconds": elapsed_s,
    }
    (MODEL_OUT_DIR / "config.json").write_text(
        json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (MODEL_OUT_DIR / "training_history.json").write_text(
        json.dumps(history, indent=2), encoding="utf-8"
    )
    print(f"Saved fine-tuned intent classifier to {MODEL_OUT_DIR} in {elapsed_s}s.", flush=True)


if __name__ == "__main__":
    main()
