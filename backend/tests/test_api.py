"""API integration tests for EduAssist AI FastAPI endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.main import EduAssistEngine, create_app


@pytest.fixture(scope="module")
def client() -> TestClient:
    cfg = Settings(gemini_api_key="")
    eng = EduAssistEngine(cfg)
    app = create_app(app_settings=cfg, engine=eng)
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["documents_loaded"] == 5
    assert "embedding_backend" in data
    assert "gemini_configured" in data


def test_list_documents_returns_five(client: TestClient) -> None:
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    docs = resp.json()
    assert len(docs) == 5
    filenames = {d["filename"] for d in docs}
    assert filenames == {
        "fees_november_2026.txt",
        "fees_january_2026.txt",
        "refunds.txt",
        "mentorship.txt",
        "devices.txt",
    }


def test_get_document_content_and_404(client: TestClient) -> None:
    ok = client.get("/api/documents/1")
    assert ok.status_code == 200
    assert "₹499" in ok.json()["content"]
    missing = client.get("/api/documents/999")
    assert missing.status_code == 404


def test_chat_rejects_empty_and_whitespace_input(client: TestClient) -> None:
    assert client.post("/api/chat", json={"question": ""}).status_code == 422
    assert client.post("/api/chat", json={"question": "   "}).status_code == 422


def test_chat_endpoint_returns_structured_response(client: TestClient) -> None:
    resp = client.post("/api/chat", json={"question": "How much is the Explorer plan?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "answered"
    assert data["language"] == "en"
    assert "499" in data["answer"]
    assert isinstance(data["sources"], list) and len(data["sources"]) >= 1
    assert data["sources"][0]["document_id"] == 1
    assert data["response_time_ms"] >= 0
