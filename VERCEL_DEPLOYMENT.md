# Single-Project Vercel Services Deployment Guide — EduAssist AI

EduAssist AI is configured for **single-project deployment** using **Vercel Services** (`vercel.json` at project root) with **one public URL**:

- **Frontend (React + Vite):** served at `/`
- **Backend (FastAPI):** served at `/api/*` and `/health` (no path stripping → zero `/api/api` duplication)

The redundant root entrypoint (`api/index.py`, root `requirements.txt`, root `requirements-vercel.txt`, and `frontend/vercel.json`) has been removed so Vercel detects **exactly two services** (`frontend` and `backend`) instead of three.

---

## 1. Exact Vercel Dashboard Settings

When importing `https://github.com/Vivekadarchini/ai-chatbot` into Vercel (one single project):

| Setting | Value |
| --- | --- |
| **Root Directory** | `.` *(project root — leave blank / default)* |
| **Framework Preset** | **Other** *(auto-configured via `vercel.json` `services`)* |
| **Build Command** | Leave empty *(Vercel builds each service automatically)* |
| **Output Directory** | Leave empty *(Vercel routes `frontend` at `/` and `backend` at `/api/*`)* |
| **Install Command** | Leave empty *(Vercel installs `frontend/package.json` and `backend/requirements.txt`)* |

### Environment Variables (Project Settings → Environment Variables)

| Variable | Value | Scope | Notes |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | `<your_rotated_gemini_api_key>` | **Production, Preview, Development** | Server-side only; never prefix with `VITE_` |
| `GEMINI_MODEL` | `gemini-2.5-flash` | **Production, Preview, Development** | Optional; defaults to `gemini-2.5-flash` |
| `ALLOWED_ORIGINS` | *(leave unset for single-project)* | Optional | Same-origin calls do not require CORS overrides |
| `VITE_API_BASE_URL` | **Do NOT set** *(leave empty)* | — | Frontend uses same-origin relative `/api/chat` URLs |

> **Security:** Rotate the Gemini API key previously shared in chat before adding it to Vercel.

---

## 2. How Model Weights & Dependencies Are Handled

- **`models/intent_classifier/trainable_weights.pt` (7.63 MB)** remains tracked in Git (never deleted) alongside `config.json` and `training_history.json`.
- **Standard Vercel Python serverless (`backend/requirements.txt`, ~37 MB):** Installs `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `numpy`, and `httpx` — fits comfortably inside Vercel's standard Python bundle limit.
  - Because `torch` (~496.6 MB) and `sentence-transformers` + MiniLM weights (~457.5 MB) total **~1.27 GB**, `backend/app/embeddings.py` and `backend/app/intent_classifier.py` gracefully detect when PyTorch is absent and run **BM25 + bilingual lexical retrieval + entity extraction + enrollment advisor + deterministic policy validation + citation verifier + live `gemini-2.5-flash`** (7/7 PASS on mandatory questions!).
- **Full ML stack (`backend/requirements-ml.txt` + `backend/Dockerfile`):** Used locally, in Docker (Hugging Face Spaces / Render / Railway), or on **Vercel Large Functions (beta, up to 5 GB on Fluid compute)** when you want PyTorch + dense MiniLM + the fine-tuned 14-intent classifier running in production.

---

## 3. Local Development & Validation

```powershell
# Full ML local install
pip install -r backend/requirements-ml.txt
npm --prefix frontend install

# Validate Vercel Services configuration locally (requires Vercel CLI or npx)
npx vercel dev --local

# Verify all 7 mandatory questions
python backend/evaluate.py

# Verify production frontend build
npm --prefix frontend run build
```

---

## 4. Stateless Serverless Memory

On cold starts, Vercel serverless instances start with an empty in-memory cache. The frontend automatically sends recent conversation turns (`history`) on every `POST /api/chat` request, and `ContextMemoryStore.hydrate_from_history()` reconstructs extracted entities, enrollment slots, and recommended plan/price seamlessly.
