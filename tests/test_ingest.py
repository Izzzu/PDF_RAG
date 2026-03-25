from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from langchain_core.documents import Document

from pdf_rag.ingest import chunk_document, ingest_document, load_document
from tests.conftest import MockStore


def test_load_document_pdf_returns_pages(tiny_pdf: Path) -> None:
    pages = load_document(tiny_pdf)
    assert len(pages) >= 1
    page_num, text = pages[0]
    assert page_num == 1
    assert isinstance(text, str)
    assert len(text) > 0


def test_load_document_markdown(tiny_md: Path) -> None:
    pages = load_document(tiny_md)
    assert pages == [(1, "## Section One\n\nHello from Markdown.\n")]


def test_load_document_unsupported_raises(tmp_path: Path) -> None:
    bad = tmp_path / "file.xyz"
    bad.write_text("data")
    with pytest.raises(ValueError, match="Unsupported file type"):
        load_document(bad)


def test_chunk_document_pdf_yields_documents(tiny_pdf: Path) -> None:
    chunks = list(chunk_document(tiny_pdf))
    assert len(chunks) >= 1
    for doc in chunks:
        assert isinstance(doc, Document)
        assert "file" in doc.metadata  # type: ignore[operator]
        assert "page" in doc.metadata  # type: ignore[operator]
        assert "chunk_index" in doc.metadata  # type: ignore[operator]
        assert doc.metadata["source_type"] == "pdf"  # type: ignore[index]
        assert doc.metadata["file"] == tiny_pdf.name  # type: ignore[index]


def test_chunk_document_markdown(tiny_md: Path) -> None:
    chunks = list(chunk_document(tiny_md))
    assert len(chunks) >= 1
    assert chunks[0].metadata["source_type"] == "markdown"  # type: ignore[index]


def test_chunk_index_is_sequential(tiny_pdf: Path) -> None:
    chunks = list(chunk_document(tiny_pdf))
    indices = [doc.metadata["chunk_index"] for doc in chunks]  # type: ignore[index]
    assert indices == list(range(len(chunks)))


def test_ingest_document_writes_to_store(tiny_pdf: Path, mock_store: MockStore) -> None:
    with patch("pdf_rag.stores.get_vector_store", return_value=mock_store):
        total = ingest_document(tiny_pdf)
    assert total > 0
    assert len(mock_store.documents) == total


def test_ingest_document_uses_settings_batch_size(tiny_pdf: Path, mock_store: MockStore) -> None:
    with patch("pdf_rag.stores.get_vector_store", return_value=mock_store):
        total = ingest_document(tiny_pdf, batch_size=1)
    assert total == len(mock_store.documents)
