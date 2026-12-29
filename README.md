# EduAssist AI — Parent Document Assistant

A Retrieval-Augmented Generation (RAG) web application built for the **XeveTech Solutions AI Engineer Technical Assessment (Task A)**. EduAssist AI answers parents' questions in **English and Tamil** strictly from five local policy documents, with deterministic policy checks, document version resolution, prompt-injection defense, and verified verbatim source citations.

> **Candidate:** Vivekadarchini C  
> **Role:** AI Engineer  
> **Company:** XeveTech Solutions

---

## Key Features

- **Grounded RAG Pipeline:** Dynamic UTF-8 loading of all 5 TXT documents, multilingual embeddings (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`), L2-normalized NumPy cosine similarity retrieval, and local `.npz` embedding cache.
- **Version Conflict Resolution:** Automatically detects effective dates (`2026-11-01` vs `2026-01-01`) and prefers the latest policy (`₹499`) unless the parent explicitly asks for historical/January pricing (`₹399`).
- **Bilingual Support (English & Tamil):** Detects Tamil script (`U+0B80–U+0BFF`), retrieves across languages using multilingual embeddings, and answers in the same language as the user's question.
- **Deterministic Policy Validation:** Rule-based numerical verification parsed directly from the retrieved documents for refund eligibility (`≤ 7 days` AND `< 3 lessons`), mentorship eligibility (`age 10–12` AND `Family` plan), and Android minimum version (`Android 9+`). Asks for missing information when eligibility cannot be confirmed.
- **Prompt Injection Defense:** Data-delimited system prompts plus injection detection that ignores override instructions and still returns document-grounded pricing.
- **Verified Verbatim Citations:** Every cited `document_id` is validated against the actually retrieved set, and every quote is checked verbatim against the source file.
- **Clean White & Violet UI:** React + Vite + Tailwind CSS interface with collapsible sidebar, conversation history (`localStorage`), clickable document preview modal, expandable supporting evidence, copy-to-clipboard, live backend health status, and Tamil typography (`Noto Sans Tamil`).

---

## Architecture Diagram

```text
Parent Question (English / Tamil)
        │
        ▼
┌──────────────────────────────┐
│  React + Vite + Tailwind UI  │  (White & Violet, Noto Sans Tamil)
└──────────────┬───────────────┘
               │  POST /api/chat
               ▼
┌──────────────────────────────┐
│        FastAPI Backend       │  (CORS, Pydantic validation, timeouts)
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│  Query Analysis & Guards     │  (Language, injection, historical date)
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│  Multilingual Embedding      │  (paraphrase-multilingual-MiniLM-L12-v2
│  + Cosine Similarity Index   │   + NumPy dot product + .npz cache)
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│  Version Resolution &        │  (Prefers latest effective_date unless
│  Relevance Threshold Gating  │   historical pricing is requested)
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│  Deterministic Policy Checks │  (Refunds, age limits, device guard)
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│  Grounded Answer Generation  │  (Gemini API via REST header key, or
│  + Verbatim Citation Check   │   transparent extractive fallback)
└──────────────┬───────────────┘
               ▼
Structured JSON { answer, sources, status, language, validation, timing }
```

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.11+ (tested on 3.14.5), FastAPI, Pydantic, Uvicorn, python-dotenv, HTTPX |
| Embeddings & Retrieval | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, NumPy cosine similarity, local `.npz` cache |
| LLM Generation | Google Gemini API (configurable free-tier model, e.g., `gemini-2.5-flash`) with transparent extractive fallback |
| Frontend | React 18, Vite, Tailwind CSS, Lucide React, Axios, Framer Motion |
| Fonts | Plus Jakarta Sans, Inter, Noto Sans Tamil |
| Storage | Five local UTF-8 TXT files, JSON/CSV evaluation reports, browser `localStorage` |
| Testing | pytest, FastAPI TestClient, automated `evaluate.py` runner |

---

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app & EduAssistEngine orchestrator
│   │   ├── config.py              # Environment-driven typed settings
│   │   ├── schemas.py             # Pydantic API models
│   │   ├── document_loader.py     # Dynamic TXT loader + date/version metadata
│   │   ├── embeddings.py          # Multilingual SentenceTransformer + cache + fallback
│   │   ├── retriever.py           # Cosine similarity + version resolution
│   │   ├── policy_validator.py    # Language, injection, numerical rules, citations
│   │   ├── prompts.py             # Data-delimited grounded Gemini prompts
│   │   └── generator.py           # Gemini REST client + extractive fallback
│   ├── documents/
│   │   ├── fees_november_2026.txt
│   │   ├── fees_january_2026.txt
│   │   ├── refunds.txt
│   │   ├── mentorship.txt
│   │   └── devices.txt
│   ├── tests/
│   │   ├── test_rag.py
│   │   └── test_api.py
│   ├── evaluate.py                # Runs the 7 mandatory assessment questions
│   ├── questions.json
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/            # Sidebar, Header, WelcomeScreen, MessageBubble, ChatInput, DocumentModal
│   │   ├── hooks/                 # useConversations (localStorage)
│   │   ├── pages/                 # ChatPage
│   │   ├── services/              # Axios API client
│   │   └── styles/                # Tailwind + Noto Sans Tamil styles
│   ├── index.html
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.js
├── reports/
│   ├── results.json
│   └── results.csv
├── Technical_Document.pdf
├── Detailed_Report.pdf
├── README.md
└── .gitignore
```

---

## Setup & Startup (Windows PowerShell)

### 1. Backend Environment Configuration

```powershell
cd backend
Copy-Item .env.example .env
```

Edit `backend/.env` and add your free-tier Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

> If `GEMINI_API_KEY` is left empty, the backend remains fully functional using a transparent, rule-grounded **extractive fallback** (`generation_mode: "extractive_fallback"`).

### 2. Install & Run Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

First startup downloads `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` and caches document embeddings under `backend/.cache/`.

### 3. Install & Run Frontend

Open a second PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`.

### 4. Production Frontend Build

```powershell
cd frontend
npm run build
```

---

## API Documentation

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns actual service health, loaded doc count, embedding backend/model, Gemini config flag, and active generation mode. |
| `GET` | `/api/documents` | Returns metadata for all 5 policy documents (`document_id`, `title`, `filename`, `topic`, `effective_date`, `is_superseded`). |
| `GET` | `/api/documents/{document_id}` | Returns original UTF-8 text and metadata for the requested document (`404` if not found). |
| `POST` | `/api/chat` | Accepts `{ "question": "..." }` and returns `{ answer, sources, status, language, retrieved_documents, validation, generation_mode, warning, response_time_ms }`. |

---

## Testing & Evaluation

### Run pytest

```powershell
cd backend
pytest -v
```

### Run the 7 Mandatory Assessment Questions

```powershell
cd backend
python evaluate.py
```

Outputs are saved automatically to `reports/results.json` and `reports/results.csv`.

---

## Known Limitations

1. **No Live Multi-Turn Coreference Resolution:** Each question is retrieved independently against the five policy documents; follow-up pronouns such as "what about after that?" without repeating the topic may require clarification.
2. **Gemini API Key Dependency for Free-Form Phrasing:** Without a configured `GEMINI_API_KEY`, the system transparently falls back to rule-grounded extractive synthesis rather than full generative paraphrasing.
3. **Single-Chunk-Per-Document Assumption:** Works accurately for the 5 concise policy files, but longer multi-section documents would require overlapping sentence-aware chunking.
4. **Heuristic Keyword Rescue Alongside Embeddings:** Lightweight Tamil/English topic patterns supplement dense retrieval for very short queries and prompt injections, which should be replaced by a fine-tuned reranker at large scale.

---

## AI Tools Disclosure

This project was developed with AI coding assistance (Google Antigravity) for scaffolding backend modules, React components, test cases, and documentation drafts. All code, policy facts, retrieval logic, test runs, evaluation outputs, and PDF reports were executed and verified locally in this workspace.
