# Full ML production container for EduAssist AI backend.
# Preserves PyTorch, SentenceTransformers (paraphrase-multilingual-MiniLM-L12-v2),
# and the fine-tuned 14-intent classifier (models/intent_classifier/trainable_weights.pt).
# Compatible with Hugging Face Spaces (Docker), Render, Railway, and Fly.io.

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.hf_cache \
    PORT=7860

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
COPY backend/requirements-ml.txt ./backend/requirements-ml.txt
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
    torch \
    && pip install --no-cache-dir -r backend/requirements-ml.txt

COPY backend/ ./backend/
COPY models/ ./models/
COPY training/train_model.py ./training/train_model.py

# Pre-download multilingual embedding model at build time so cold starts stay fast.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')"

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-7860}"]
