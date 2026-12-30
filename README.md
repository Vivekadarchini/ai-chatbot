# EduAssist AI — Parent Document Assistant

A production-quality, parent-facing Retrieval-Augmented Generation (RAG) web application built for the **XeveTech Solutions AI Engineer Technical Assessment (Task A)**. EduAssist AI answers parents' questions in **English, Tamil, and reasonable Tanglish** strictly from five local policy documents — with contextual follow-up resolution, document version conflict resolution, prompt-injection defense, and human-readable verbatim source citations.

> **Candidate:** Vivekadarchini C  
> **Role:** AI Engineer  
> **Company:** XeveTech Solutions

---

## Key Features

### Parent-Facing Experience (White & Violet UI)
- **Zero Technical Clutter:** No Knowledge Base browser, filenames, document IDs, model names, Gemini branding, backend status pills, or similarity scores exposed in the parent UI.
- **Collapsible Sidebar (`#FAF9FF`):** EduAssist AI logo, Collapse rail / mobile drawer, **New Chat**, live **Search Chats**, conversation history grouped by **Pinned / Today / Yesterday / Previous 7 Days / Older**, inline **Rename**, **Pin / Unpin**, **Delete**, and bottom **Settings** + **Help & Support**.
- **Minimal Top Header:** Sidebar toggle, auto-generated conversation title, language selector (**Auto Detect / English / தமிழ்**), and conversation options menu.
- **Welcome Screen:** Centered empty state with 4 interactive suggestion cards (*Plans & Pricing*, *Refunds & Cancellation*, *Mentorship*, *Device Support*).
- **Conversational Controls:** Markdown formatting (paragraphs, bullets, tables), user message **Edit** (regenerates conversation branch) & **Copy**, assistant **Copy**, **Regenerate**, **Helpful / Not helpful** feedback (stored locally), **Stop generation** (`AbortController`), **Retry** on error, per-conversation unsent drafts, and floating **Scroll to bottom** button.
- **Human-Readable Source Citations:** Compact expandable chips labeled *Source: Plans & Pricing*, *Source: January 2026 Pricing*, *Source: Refund Policy*, *Source: Mentorship Policy*, or *Source: Device Policy*, revealing only the exact supporting excerpt.
- **Settings & Help Modals:** Appearance spacing (`Comfortable` / `Compact`), text size (`Small` / `Medium` / `Large`), language preference, save history toggle, Enter-to-send toggle, privacy disclosure, and confirmed *Clear all conversations*. Help guide contains zero invented contact details.

### RAG & Safety Architecture
- **Five Untouched Policy Documents:** Dynamic UTF-8 loader with ISO effective-date parsing (`2026-11-01` vs `2026-01-01`) and superseded version flagging.
- **Multilingual Dense Retrieval:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` with L2-normalized NumPy cosine similarity and SHA-256 keyed `.npz` disk cache.
- **Multi-Turn Follow-Up Context:** Resolves short follow-up replies (e.g., *"Can I get a refund?"* → *"5 days ago and 2 lessons."*) using recent **user** turns without ever letting history override policy documents.
- **Version Conflict Resolution:** Prefers the latest pricing (`₹499`) unless historical/January pricing (`₹399`) is explicitly requested.
- **Deterministic Numerical Checks & Safety:** Parses thresholds directly from retrieved docs (`≤ 7 days` & `< 3 lessons`, `age 10–12` & `Family`, `Android 9+`), blocks prompt injections, strips any inline `[ID]` markers from LLM prose, and verifies every cited quote verbatim.
- **Resilient Generation:** Header-authenticated Google Gemini REST API (`gemini-2.5-flash`) with transparent extractive fallback during missing API keys or transient `503`/timeout errors.

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.11+ (tested on 3.14.5), FastAPI, Pydantic, Uvicorn, python-dotenv, HTTPX |
| Embeddings & Retrieval | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, NumPy cosine similarity, local `.npz` cache |
| LLM Generation | Google Gemini API (`gemini-2.5-flash`, configurable free-tier model) with grounded extractive fallback |
| Frontend | React 18, Vite 6, Tailwind CSS 3, Lucide React, Axios, Framer Motion, React Markdown (`remark-gfm`) |
| Typography | Plus Jakarta Sans, Inter, Noto Sans Tamil |
| Storage | Five local UTF-8 TXT files, JSON/CSV evaluation reports, browser `localStorage` |
| Testing | pytest (32 tests), FastAPI TestClient, automated `evaluate.py` runner (7/7 PASS) |

---

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI endpoints & contextual EduAssistEngine
│   │   ├── config.py              # Environment-driven typed settings
│   │   ├── schemas.py             # Backward-compatible Pydantic models
│   │   ├── document_loader.py     # Dynamic TXT loader + display titles & dates
│   │   ├── embeddings.py          # Multilingual SentenceTransformer + .npz cache
│   │   ├── retriever.py           # Cosine similarity + version resolution
│   │   ├── policy_validator.py    # Language, Tanglish, follow-ups, rules, citations
│   │   ├── prompts.py             # Data-delimited parent-friendly prompts
│   │   └── generator.py           # Gemini REST client + ID stripping + fallback
│   ├── documents/                 # 5 untouched UTF-8 policy TXT files
│   ├── tests/                     # 32 pytest unit & API integration tests
│   ├── evaluate.py                # Runs the 7 mandatory assessment questions
│   ├── questions.json
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/            # BrandLogo, Sidebar, Header, WelcomeScreen, MessageBubble, ChatInput, SettingsModal, HelpModal
│   │   ├── hooks/                 # useConversations, useSettings (localStorage)
│   │   ├── pages/                 # ChatPage
│   │   ├── services/              # Axios API client (with AbortController support)
│   │   └── styles/                # White & Violet theme + Markdown + Tamil styles
│   ├── package.json
│   └── vite.config.js
├── reports/                       # results.json & results.csv
├── Technical_Document.pdf         # 2-page technical specification
├── Detailed_Report.pdf            # 2-page evaluation & verification report
└── README.md
```

---

## Setup & Startup (Windows PowerShell)

### 1. Backend Environment Configuration
```powershell
cd backend
Copy-Item .env.example .env
```
Add your free-tier Gemini API key inside `backend/.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```
*(`.env` is git-ignored. Never commit credentials.)*

### 2. Start Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --reload-dir app --port 8000
```

### 3. Start Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://127.0.0.1:5173/`**.

### 4. Production Build & Tests
```powershell
npm --prefix frontend run build
python -m pytest backend/tests -v
python backend/evaluate.py
```

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Internal health check (loaded document count, embedding backend, generation mode). Not displayed in parent UI. |
| `GET` | `/api/documents` | Internal metadata list for the 5 policy files. Not exposed in parent UI. |
| `GET` | `/api/documents/{document_id}` | Returns original UTF-8 text (`404` if missing). |
| `POST` | `/api/chat` | Accepts `{ question, history?, preferred_language? }` and returns structured answer, human-readable `display_title` citations, internal traceability fields, and status. |

> **Production Note:** Restrict `/api/documents*` and `/health` diagnostics behind authentication in a public production deployment.

---

## Known Limitations & Honest Disclosure

- **External AI availability:** Free-tier `gemini-2.5-flash` occasionally returns transient `503 Service Unavailable`; the backend transparently falls back to deterministic extractive synthesis so parents still receive grounded answers.
- **No user authentication:** Conversations and preferences are stored locally in browser `localStorage` without login.
- **Automated Chrome DevTools QA:** Interactive click/viewport automation via `chrome_devtools` could not connect because Chrome remote debugging (`DevToolsActivePort`) was disabled on the host; desktop (`1440×900`) and mobile (`390×844`) layout screenshots, static UI hygiene audit, live HTTP multi-turn tests, production build, and 32 pytest tests were executed directly.
- **AI Tools Disclosure:** Developed with Google Antigravity coding assistance. All code, tests, evaluation outputs, API checks, screenshots, and PDF reports were executed and verified locally.
