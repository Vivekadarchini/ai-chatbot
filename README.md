# EduAssist AI — Domain-Specific Education Policy Assistant

A production-quality, parent-facing Retrieval-Augmented Generation (RAG) web application upgraded with a **genuinely fine-tuned multilingual intent classifier**, **hybrid dense + BM25 + intent retrieval**, **multilingual entity extraction**, and **per-conversation structured contextual memory** for the **XeveTech Solutions AI Engineer Technical Assessment (Task A)**.

> **Candidate:** Vivekadarchini C  
> **Role:** AI Engineer  
> **Company:** XeveTech Solutions

---

## Hybrid AI Architecture

1. **Multilingual Dense Embeddings:** Cached `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-dim, L2-normalized NumPy vectors).
2. **Fine-Tuned Intent Classifier (`models/intent_classifier/`):** Trained via real PyTorch backpropagation (`encoder.layer.11` + `pooler` + multi-label MLP head, **1,999,310 trainable parameters**) across **14 domain intents** with early stopping on validation Macro-F1.
3. **BM25 Lexical Retrieval:** Exact-term scoring with lightweight Tamil/Tanglish synonym bridging.
4. **Hybrid Fusion & Reranking:** `0.55 × Dense + 0.25 × BM25 + 0.20 × Intent Probability` (never relying exclusively on intent alone), plus effective-date version conflict resolution (`Nov 2026 ₹499` vs `Jan 2026 ₹399`).
5. **Multilingual Entity Extraction (`entity_extractor.py`):** Extracts child age, number of children, lessons watched, days since payment, plan name, payment date, device type, OS version, simultaneous devices, and requested historical date — supporting numeric and written words (*"five days"*, *"anju naal"*, *"ஐந்து நாட்கள்"*, *"two classes"*, *"rendu class"*, *"இரண்டு பாடங்கள்"*).
6. **Per-Conversation Contextual Memory & Enrollment Advisor (`context_memory.py`, `enrollment_advisor.py`):** Strictly isolated per `conversation_id`, tracking active policy topic, entities (with correction support), and enrollment requirement-gathering slots (`num_children`, `child_ages`, `wants_mentorship`, `recommended_plan`) without ever collecting PII or inventing admission links/discounts.
7. **Deterministic Policy Validation & Citations:** Parses thresholds directly from the 5 untouched TXT documents, handles typos/greetings/gratitude (`"Thank you"`, `"நன்றி"`), strips inline `[ID]` tags, resists prompt injections, and exposes only human-readable policy labels to parents.
8. **Grounded Generation:** `gemini-2.5-flash` REST API (header key protection) with transparent extractive fallback on transient `503`/timeout errors or missing keys.

---

## Fine-Tuning Dataset & Hardware

- **Hardware Inspected:** Windows 11, **12 CPU cores**, **31.75 GB RAM** (~14.4 GB free), **CPU-only** (`torch 2.13.0+cpu`, `CUDA: False`). Reused the locally cached `paraphrase-multilingual-MiniLM-L12-v2` checkpoint (zero extra large downloads).
- **Dataset (`training/prepare_dataset.py`):**
  - Raw examples: **260** across 14 intents (`CURRENT_PRICING`, `HISTORICAL_PRICING`, `FAMILY_PLAN`, `EXPLORER_PLAN`, `REFUND_POLICY`, `REFUND_ELIGIBILITY`, `CANCELLATION`, `MENTORSHIP_ELIGIBILITY`, `MENTORSHIP_DURATION`, `DEVICE_SUPPORT`, `OFFLINE_DOWNLOAD`, `UNKNOWN_INFORMATION`, `OUT_OF_SCOPE`, `PROMPT_INJECTION`).
  - Anti-leakage check against the 7 reserved XeveTech questions (`cosine ≥ 0.85`): **3 removed**.
  - Semantic deduplication (`cosine ≥ 0.94`): **9 removed**.
  - Clean dataset: **248** unique examples (`en: 103`, `tanglish: 66`, `ta: 51`, `mixed: 28`), split stratified into `train.jsonl` (**170**), `validation.jsonl` (**39**), `test.jsonl` (**39**).
- **Training Configuration (`training/train_model.py`):**
  - Random seed: `42`, `AdamW` (`encoder_lr=3e-5`, `head_lr=2e-3`, `weight_decay=0.01`), cosine LR schedule, `BCEWithLogitsLoss` with positive class weighting, batch size `16`, patience `6`.
  - Precomputed frozen layer-0..10 hidden states once for exact, fast CPU backpropagation of layer 11 + pooler + head (**47.99s total**).
  - Best epoch: **10** (`val_macro_f1 = 0.8509`, early stopped at epoch **16**, tuned threshold **`0.675`**).

---

## Actual Model Comparison (Held-Out `test.jsonl`, n = 39)

| Model | Primary Acc | Exact Multi-Label | Macro P | Macro R | Macro F1 | Micro F1 | Tamil Acc / Micro-F1 | Tanglish Micro-F1 | Latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Zero-Shot Baseline (frozen MiniLM) | 0.744 | 0.462 | 0.611 | 0.819 | 0.668 | 0.660 | 0.286 / 0.400 | 0.759 | 5.79 ms |
| Frozen MiniLM + LogisticRegression | 0.667 | 0.667 | 0.821 | 0.710 | 0.724 | 0.723 | 0.429 / 0.400 | 0.741 | 7.36 ms |
| **Fine-Tuned MiniLM (Adopted)** | **0.692** | **0.692** | **0.776** | **0.777** | **0.758** | **0.759** | **0.571 / 0.588** | **0.786** | **5.50 ms** |

Saved verbatim in [`reports/model_comparison.json`](reports/model_comparison.json) (including full 14×14 confusion matrices). **Macro-F1 improved +9.1 points** and **Tamil accuracy doubled (28.6% → 57.1%)** over the untrained baseline.

---

## Parent-Facing White & Violet UI

All technical details (Knowledge Base browser, filenames, IDs, model/Gemini branding, backend status pills, similarity scores, training metrics) are strictly hidden from parents:
- Collapsible sidebar (`#FAF9FF`) with **New Chat**, live **Search Chats**, grouped history (*Pinned / Today / Yesterday / Previous 7 Days / Older*), **Rename**, **Pin/Unpin**, **Delete**, **Settings**, and **Help & Support**.
- Minimal header with **Language selector** (*Auto Detect / English / தமிழ்*) and chat options menu.
- Centered welcome screen with 2×2 interactive suggestion cards.
- Markdown answers (bullets, tables), user **Copy & Edit** (branch regeneration), assistant **Copy**, **Regenerate**, local **Helpful / Not helpful** feedback, expandable *Source: …* policy excerpts, **Stop generation**, **Retry**, unsent drafts, and floating **Scroll to bottom**.

---

## Setup, Training & Verification (Windows PowerShell)

```powershell
# 1. Backend env
cd backend
Copy-Item .env.example .env    # Set GEMINI_API_KEY and GEMINI_MODEL=gemini-2.5-flash

# 2. (Optional) Re-run dataset preparation, fine-tuning & comparison
python training/prepare_dataset.py
python training/train_model.py
python training/evaluate_model.py

# 3. Tests & 7-question evaluation
python -m pytest backend/tests -v
python backend/evaluate.py

# 4. Run Backend (Terminal 1)
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --reload-dir backend/app

# 5. Run Frontend (Terminal 2)
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

---

## Known Limitations & Honest Disclosure

- **Small fine-tuning corpus (n = 248):** While Macro-F1 rose from `0.668` to `0.758`, the confusion matrix shows 2 `REFUND_POLICY` samples misclassified as `PROMPT_INJECTION`, confirming why hybrid retrieval never relies exclusively on predicted intent.
- **Transient free-tier Gemini `503`:** Handled cleanly by grounded extractive synthesis (`Q3` & `Q4` fell back seamlessly during the final 7/7 run).
- **Automated Chrome DevTools QA:** Interactive click/viewport automation via `chrome_devtools` could not connect because Chrome remote debugging (`DevToolsActivePort`) was disabled on the host.
- **GitHub push:** Local commits stay on branch `main` until user authorization and Git Credential Manager sign-in.
- **AI Tools Disclosure:** Built with Google Antigravity assistance; all training, evaluation, tests (**45/45 pytest**, **7/7 assessment**, **49/49 additional audit suite**, **6/6 security checks**), and reports were executed and verified locally.
