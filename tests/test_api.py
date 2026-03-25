from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from pdf_rag.api import app, sessions
from tests.conftest import MockStore

_TOKEN = "changeme"
_AUTH = {"Authorization": f"Bearer {_TOKEN}"}


@pytest.fixture(autouse=True)
def clear_sessions() -> None:
    """Reset in-process session memory before each test."""
    sessions.clear()


@pytest.fixture()
def client(mock_store: MockStore) -> Generator[TestClient, None, None]:
    with patch("pdf_rag.api.get_vector_store", return_value=mock_store):
        yield TestClient(app)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def test_ingest_requires_auth(client: TestClient, tiny_pdf: Path) -> None:
    with open(tiny_pdf, "rb") as f:
        resp = client.post("/ingest", files={"file": ("tiny.pdf", f, "application/pdf")})
    assert resp.status_code == 401


def test_chat_requires_auth(client: TestClient) -> None:
    resp = client.post("/chat", json={"session_id": "s1", "message": "hello"})
    assert resp.status_code == 401


def test_collections_requires_auth(client: TestClient) -> None:
    assert client.get("/collections").status_code == 401
    assert client.delete("/collections").status_code == 401


# ---------------------------------------------------------------------------
# /ingest
# ---------------------------------------------------------------------------


def test_ingest_pdf(client: TestClient, tiny_pdf: Path, mock_store: MockStore) -> None:
    with patch("pdf_rag.api.ingest_document", return_value=5) as mock_ingest:
        with open(tiny_pdf, "rb") as f:
            resp = client.post(
                "/ingest",
                files={"file": ("tiny.pdf", f, "application/pdf")},
                headers=_AUTH,
            )
    assert resp.status_code == 200
    body = resp.json()
    assert body["chunks"] == 5
    assert body["file"] == "tiny.pdf"
    mock_ingest.assert_called_once()


def test_ingest_unsupported_type(client: TestClient) -> None:
    resp = client.post(
        "/ingest",
        files={"file": ("data.csv", b"col1,col2\n1,2", "text/csv")},
        headers=_AUTH,
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# /chat
# ---------------------------------------------------------------------------


def test_chat_empty_store_returns_409(client: TestClient) -> None:
    resp = client.post("/chat", json={"session_id": "s1", "message": "hi"}, headers=_AUTH)
    assert resp.status_code == 409


def test_chat_returns_answer(mock_store: MockStore) -> None:
    from langchain_core.documents import Document

    mock_store.add_documents(
        [
            Document(
                page_content="Paris is the capital of France.",
                metadata={"file": "f.pdf", "page": 1},
            )
        ]
    )

    fake_message = MagicMock()
    fake_message.content = "Paris"
    fake_message.type = "ai"
    fake_state = {"messages": [fake_message]}

    mock_agent = MagicMock()
    mock_agent.stream.return_value = iter([fake_state])

    with (
        patch("pdf_rag.api.get_vector_store", return_value=mock_store),
        patch("pdf_rag.api.get_chat_agent", return_value=mock_agent),
    ):
        client = TestClient(app)
        resp = client.post(
            "/chat",
            json={"session_id": "s1", "message": "What is the capital of France?"},
            headers=_AUTH,
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["answer"] == "Paris"
    assert isinstance(body["sources"], list)


# ---------------------------------------------------------------------------
# /collections
# ---------------------------------------------------------------------------


def test_get_collection(client: TestClient, mock_store: MockStore) -> None:
    from langchain_core.documents import Document

    mock_store.add_documents([Document(page_content="x", metadata={})])
    resp = client.get("/collections", headers=_AUTH)
    assert resp.status_code == 200
    body = resp.json()
    assert "collection" in body
    assert body["chunks"] == 1


def test_delete_collection(client: TestClient, mock_store: MockStore) -> None:
    from langchain_core.documents import Document

    mock_store.add_documents([Document(page_content="x", metadata={})])
    with patch("pdf_rag.api.get_vector_store", return_value=mock_store):
        resp = client.delete("/collections", headers=_AUTH)
    assert resp.status_code == 200
    assert resp.json() == {"status": "purged"}
    assert mock_store.count() == 0
