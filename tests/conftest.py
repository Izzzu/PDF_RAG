from __future__ import annotations

import os
from pathlib import Path

import pymupdf  # type: ignore[import-untyped]
import pytest
from langchain_core.documents import Document


# ---------------------------------------------------------------------------
# Ensure a dummy API key is present before any module-level settings are read
# ---------------------------------------------------------------------------
os.environ.setdefault("OPENAI_API_KEY", "sk-test")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def tiny_pdf(tmp_path: Path) -> Path:
    """A single-page synthetic PDF with a Markdown-style header and body text."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "## Section One\nHello world. This is a test document.")  # type: ignore[union-attr]
    path = tmp_path / "tiny.pdf"
    doc.save(str(path))  # type: ignore[union-attr]
    doc.close()
    return path


@pytest.fixture()
def tiny_md(tmp_path: Path) -> Path:
    """A minimal Markdown file."""
    path = tmp_path / "tiny.md"
    path.write_text("## Section One\n\nHello from Markdown.\n", encoding="utf-8")
    return path


class MockStore:
    """In-memory VectorStoreAdapter for use in unit tests."""

    def __init__(self) -> None:
        self.documents: list[Document] = []

    def add_documents(self, docs: list[Document]) -> None:
        self.documents.extend(docs)

    def similarity_search(self, query: str, k: int = 4) -> list[Document]:
        return self.documents[:k]

    def count(self) -> int:
        return len(self.documents)

    def delete_collection(self) -> None:
        self.documents.clear()


@pytest.fixture()
def mock_store() -> MockStore:
    return MockStore()
