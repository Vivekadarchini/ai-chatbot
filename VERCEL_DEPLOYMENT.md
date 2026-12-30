# Vercel & GitHub Deployment Guide — EduAssist AI

This guide documents **actual measured bundle sizes**, **Vercel serverless compatibility**, and **two safe deployment options** — preserving the full fine-tuned ML architecture without removing any trained model silently.

---

## 1. Measured Model & Bundle Sizes (Actual Local Measurements)

| Artifact / Package | Actual Size | Vercel 250 MB Limit |
| --- | --- | --- |
| `models/intent_classifier/trainable_weights.pt` | **7.63 MB** | Fits in Git & Docker |
| `backend/.cache/embeddings_*.npz` (5 docs) | **0.009 MB (9 KB)** | Fits anywhere |
| `torch` (CPU wheel) | **496.6 MB** | Exceeds limit |
| `scipy` | **109.5 MB** | Exceeds limit |
| `transformers` | **99.9 MB** | Exceeds limit |
| `sklearn` | **42.5 MB** | Exceeds limit |
| `numpy` + `tokenizers` + `huggingface_hub` + `sentence_transformers` | **50.3 MB** | — |
| `fastapi` + `pydantic` + `httpx` | **5.8 MB** | Fits easily |
| **Full Python ML Packages Total** | **804.6 MB** | **Over 3× limit** |
| **HF `paraphrase-multilingual-MiniLM-L12-v2` weights** | **457.51 MB** | **Over limit** |
| **Complete Full-ML Bundle** | **~1,270 MB (1.27 GB)** | **Does NOT fit on Vercel serverless** |
| **Lightweight Vercel Serverless Bundle (`requirements.txt`)** | **~36.9 MB** | **Fits comfortably (< 250 MB)** |

> **Why we did NOT pretend PyTorch fits on Vercel:** Vercel Python Serverless Functions enforce a **250 MB unzipped limit**. Putting `torch` + `sentence-transformers` + MiniLM weights into Vercel fails deployment with a bundle-size error.

---

## 2. Option A (Recommended): Full ML Backend + Vercel Frontend

Preserves **100%** of the architecture:
- `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
- Fine-tuned 14-intent PyTorch classifier (`models/intent_classifier/trainable_weights.pt`, now tracked in Git via `.gitignore` exception!)
- BM25 hybrid retrieval + entity extraction + enrollment advisor + `gemini-2.5-flash`

### Step 1: Deploy Full ML Backend with Docker (Free Tier)
Use **`backend/Dockerfile`** on **Hugging Face Spaces (Docker, Free 16 GB RAM)**, **Render**, or **Railway**:

1. Create a new **Docker Space** on Hugging Face Spaces (or Web Service on Render pointing to `backend/Dockerfile`).
2. Connect your GitHub repo (`https://github.com/Vivekadarchini/ai-chatbot`).
3. Set environment variables / secrets:
   ```env
   GEMINI_API_KEY=<your_rotated_gemini_api_key>
   GEMINI_MODEL=gemini-2.5-flash
   ALLOWED_ORIGINS=https://your-eduassist.vercel.app
   ```
4. Once deployed, copy the backend HTTPS URL (e.g., `https://vivekadarchini-eduassist.hf.space`) and verify `GET /health` returns `"status": "ok"`.

### Step 2: Deploy React Frontend on Vercel
1. Go to https://vercel.com/new and import `Vivekadarchini/ai-chatbot`.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variable:
   ```env
   VITE_API_BASE_URL=https://your-backend-url-here
   ```
4. Click **Deploy**. (`frontend/vercel.json` handles SPA routing.)

---

## 3. Option B (All-in-One Vercel Free Tier — Lightweight Serverless Mode)

Deploys **both** `frontend/` and `api/index.py` on **one single Vercel project** using root `vercel.json` and root `requirements.txt` (~37 MB).

- **What works:** React UI, BM25 lexical retrieval + bilingual synonym bridge, entity extraction (EN/TA/Tanglish written numbers), enrollment advisor, deterministic policy validation, citation verifier, greetings/gratitude, prompt-injection guards, stateless cold-start `history` hydration, and live **`gemini-2.5-flash`**.
- **What is honestly disabled on Option B (due to Vercel's 250 MB limit):** PyTorch dense embeddings and the PyTorch fine-tuned intent classifier (`force_lexical_fallback=True`, `enable_intent_classifier=False`).

### Steps
1. Go to https://vercel.com/new and import `Vivekadarchini/ai-chatbot`.
2. Keep **Root Directory** at `.` (project root — uses `vercel.json`).
3. Add Environment Variables:
   ```env
   GEMINI_API_KEY=<your_rotated_gemini_api_key>
   GEMINI_MODEL=gemini-2.5-flash
   ```
4. Leave `VITE_API_BASE_URL` **unset** (so frontend calls `/api/chat` on the same Vercel domain!).
5. Click **Deploy**.

---

## 4. Required Environment Variables Summary

| Variable | Where | Required? | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Backend / Vercel | Yes (for live Gemini) | Free-tier Gemini API key (rotate key pasted in chat before deploying!) |
| `GEMINI_MODEL` | Backend / Vercel | Optional | Defaults to `gemini-2.5-flash` |
| `ALLOWED_ORIGINS` | Backend (Option A) | Yes (Option A) | Comma-separated Vercel frontend URL(s) for CORS |
| `VITE_API_BASE_URL` | Frontend (Option A) | Yes (Option A only) | Full HTTPS URL of deployed ML backend (leave empty for Option B / local Vite proxy) |

---

## 5. GitHub Push Checklist (Before Deploying)

1. Verify `backend/.env` is **not** committed (`git status`).
2. Verify `models/intent_classifier/trainable_weights.pt` (7.63 MB) **is** tracked (`git ls-files models/intent_classifier/`).
3. Authenticate personal GitHub account (`Vivekadarchini`) in Git Credential Manager:
   ```powershell
   git ls-remote origin
   ```
4. Push branch `main`:
   ```powershell
   git push -u origin main
   ```

---

## 6. Stateless Serverless Conversation Memory

On Vercel serverless cold starts, in-memory `ContextMemoryStore` starts empty. Our frontend always sends the last 6 conversation turns (`history`) in `POST /api/chat`, and `ContextMemoryStore.hydrate_from_history()` now reconstructs:
- All prior extracted entities (`days_since_payment`, `lessons_watched`, `child_age`, `plan_name`, etc.)
- Active enrollment slots (`num_children`, `child_ages`, `wants_mentorship`, `last_asked_slot`)
- Previously recommended plan & price (`recommended_plan`, `recommended_price`)

This guarantees multi-turn follow-ups and corrections work across cold starts without requiring an external database.
