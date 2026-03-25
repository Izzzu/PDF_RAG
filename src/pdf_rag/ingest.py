from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import batched
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, cast

try:
    import pymupdf.layout  # type: ignore[import-untyped]  # noqa: F401 — optional plugin
except ModuleNotFoundError:
    pass
import pymupdf4llm  # type: ignore[import-untyped]
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter

from pdf_rag.settings import settings

if TYPE_CHECKING:
    from pdf_rag.stores import VectorStoreAdapter

_HEADERS_TO_SPLIT_ON: list[tuple[str, str]] = [
    ("#", "Header 1"),
    ("##", "Header 2"),
    ("###", "Header 3"),
]

_SUPPORTED_SUFFIXES: frozenset[str] = frozenset({".pdf", ".md", ".txt"})


class DocumentChunkMetadata(TypedDict):
    file: str
    page: int
    chunk_index: int
    source_type: str  # "pdf" | "markdown" | "text"


def _normalize_bold_headers(text: str) -> str:
    """Promote stand-alone bold lines to H3 so the splitter picks them up."""
    return re.sub(r"(\n\n)\*\*(.+?)\*\*(\n\n)", r"\1### \2\3", text)


def _detect_sections(text: str) -> Iterator[str]:
    """Split Markdown text on headers and yield non-empty section strings."""
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=_HEADERS_TO_SPLIT_ON,
        strip_headers=False,
    )
    for section in splitter.split_text(text):
        content = section.page_content.strip()
        if content:
            yield content


def _source_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix == ".md":
        return "markdown"
    return "text"


def load_document(path: Path) -> list[tuple[int, str]]:
    """Load a document and return a list of (page_number, text) pairs.

    For PDFs each element is one page.  For Markdown/text the whole file
    is returned as a single element with page number 1.
    """
    suffix = path.suffix.lower()
    if suffix not in _SUPPORTED_SUFFIXES:
        raise ValueError(
            f"Unsupported file type '{suffix}'. Supported: {sorted(_SUPPORTED_SUFFIXES)}"
        )

    if suffix == ".pdf":
        pages = cast(
            list[dict[str, object]],
            pymupdf4llm.to_markdown(doc=path, page_chunks=True, use_ocr=True),  # type: ignore[union-attr]
        )
        return [(i + 1, str(page["text"])) for i, page in enumerate(pages)]

    raw = path.read_text(encoding="utf-8")
    return [(1, raw)]


def chunk_document(path: Path) -> Iterator[Document]:
    """Chunk a PDF, Markdown, or text file into LangChain Documents."""
    src_type = _source_type(path)
    chunk_index = 0

    for page_number, raw_text in load_document(path):
        normalized = _normalize_bold_headers(raw_text)
        for section_text in _detect_sections(normalized):
            metadata: DocumentChunkMetadata = {
                "file": path.name,
                "page": page_number,
                "chunk_index": chunk_index,
                "source_type": src_type,
            }
            yield Document(page_content=section_text, metadata=metadata)
            chunk_index += 1


def ingest_document(path: Path, batch_size: int | None = None) -> int:
    """Chunk a document and upload all chunks to the configured vector store.

    Returns the total number of chunks indexed.
    """
    from pdf_rag.stores import get_vector_store  # local import avoids circular dep

    effective_batch_size = batch_size if batch_size is not None else settings.ingest_batch_size
    store: VectorStoreAdapter = get_vector_store()
    total = 0

    for batch in batched(chunk_document(path), effective_batch_size):
        docs = list(batch)
        if not docs:
            continue
        store.add_documents(docs)
        total += len(docs)

    return total
