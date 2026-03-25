from __future__ import annotations

import os

import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from pdf_rag.chat import format_citations, get_chat_model, make_retrieve_context_tool
from tests.conftest import MockStore


def test_get_chat_model_openai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("PDF_RAG_LLM_PROVIDER", "openai")
    # Re-read settings with patched env
    import importlib
    import pdf_rag.settings as s_mod
    importlib.reload(s_mod)
    import pdf_rag.chat as chat_mod
    importlib.reload(chat_mod)
    model = chat_mod.get_chat_model()
    assert isinstance(model, ChatOpenAI)


def test_get_chat_model_anthropic(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("PDF_RAG_LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("PDF_RAG_LLM_MODEL", "claude-haiku-4-5-20251001")
    import importlib
    import pdf_rag.settings as s_mod
    importlib.reload(s_mod)
    import pdf_rag.chat as chat_mod
    importlib.reload(chat_mod)
    from langchain_anthropic import ChatAnthropic
    model = chat_mod.get_chat_model()
    assert isinstance(model, ChatAnthropic)


def test_get_chat_model_unknown_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PDF_RAG_LLM_PROVIDER", "unknown-llm")
    import importlib
    import pdf_rag.settings as s_mod
    importlib.reload(s_mod)
    import pdf_rag.chat as chat_mod
    importlib.reload(chat_mod)
    with pytest.raises(ValueError, match="Unknown LLM provider"):
        chat_mod.get_chat_model()


def test_retrieve_tool_name(mock_store: MockStore) -> None:
    tool = make_retrieve_context_tool(mock_store)
    assert hasattr(tool, "name")
    assert tool.name == "retrieve_context"  # type: ignore[union-attr]


def test_format_citations_empty() -> None:
    assert format_citations([]) == ""


def test_format_citations_with_docs() -> None:
    docs = [
        Document(page_content="a", metadata={"file": "doc.pdf", "page": 1}),
        Document(page_content="b", metadata={"file": "doc.pdf", "page": 5}),
    ]
    result = format_citations(docs)
    assert "Sources:" in result
    assert "doc.pdf" in result
    assert "page 1" in result
    assert "page 5" in result
