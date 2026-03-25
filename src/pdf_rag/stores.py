from __future__ import annotations

from functools import lru_cache
from typing import Protocol, runtime_checkable

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from pdf_rag.settings import settings


@runtime_checkable
class VectorStoreAdapter(Protocol):
    """Common interface for all vector store backends."""

    def add_documents(self, docs: list[Document]) -> None: ...
    def similarity_search(self, query: str, k: int = 4) -> list[Document]: ...
    def count(self) -> int: ...
    def delete_collection(self) -> None: ...


class ChromaAdapter:
    """Chroma-backed vector store adapter."""

    def __init__(self) -> None:
        from langchain_chroma import Chroma

        self._store = Chroma(
            collection_name=settings.chroma_collection,
            embedding_function=_build_embedding_function(),
            persist_directory=settings.chroma_dir,
        )

    def add_documents(self, docs: list[Document]) -> None:
        self._store.add_documents(docs)

    def similarity_search(self, query: str, k: int = 4) -> list[Document]:
        return self._store.similarity_search(query, k=k)

    def count(self) -> int:
        return self._store._collection.count()  # type: ignore[no-any-return]

    def delete_collection(self) -> None:
        self._store.delete_collection()


# ---------------------------------------------------------------------------
# v2 stub — uncomment and implement when Pinecone support is added
# ---------------------------------------------------------------------------
# class PineconeAdapter:
#     def __init__(self) -> None: ...
#     def add_documents(self, docs: list[Document]) -> None: ...
#     def similarity_search(self, query: str, k: int = 4) -> list[Document]: ...
#     def count(self) -> int: ...
#     def delete_collection(self) -> None: ...
# ---------------------------------------------------------------------------


def _build_embedding_function() -> Embeddings:
    """Return the configured embedding model instance."""
    if settings.embedding_provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(
            model=settings.embedding_model,
            api_key=settings.openai_api_key or None,  # type: ignore[arg-type]
        )

    if settings.embedding_provider == "huggingface":
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(model_name=settings.embedding_model)

    raise ValueError(
        f"Unknown embedding provider '{settings.embedding_provider}'. "
        "Supported: 'openai', 'huggingface'."
    )


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStoreAdapter:
    """Return the configured vector store adapter (singleton per process).

    Call ``get_vector_store.cache_clear()`` in tests to force a fresh instance.
    """
    if settings.vector_store == "chroma":
        return ChromaAdapter()

    # v2: add "pinecone" branch here
    raise ValueError(f"Unknown vector store '{settings.vector_store}'. Supported: 'chroma'.")
