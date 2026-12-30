"""
Vercel Python Serverless entrypoint (lightweight mode).

NOTE: Full PyTorch + SentenceTransformers + MiniLM weights total ~1.27 GB, which
exceeds Vercel's 250 MB serverless bundle limit. For full ML inference (dense
MiniLM + fine-tuned 14-intent classifier), deploy `backend/Dockerfile` to Hugging Face
Spaces, Render, or Railway and set `VITE_API_BASE_URL` on Vercel.

On Vercel serverless without PyTorch installed, this entrypoint transparently runs
in lightweight grounded mode (BM25 + entity extraction + enrollment advisor +
deterministic policy validator + citation verifier + Gemini 2.5 Flash).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.main import EduAssistEngine, create_app

_HAS_FULL_ML = (
    importlib.util.find_spec("torch") is not None
    and importlib.util.find_spec("sentence_transformers") is not None
)

# Force lexical+BM25 fallback cleanly when PyTorch is absent on Vercel serverless.
_engine = EduAssistEngine(
    settings,
    force_lexical_fallback=not _HAS_FULL_ML,
    enable_intent_classifier=_HAS_FULL_ML,
)
app = create_app(app_settings=settings, engine=_engine)
