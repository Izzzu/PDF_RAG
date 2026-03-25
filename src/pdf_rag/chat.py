from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import tool

from pdf_rag.settings import settings

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable

    from pdf_rag.stores import VectorStoreAdapter


def get_chat_model() -> BaseChatModel:
    """Return the configured LLM, importing only the required provider SDK."""
    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.llm_model,
            temperature=0,
            api_key=settings.openai_api_key or None,  # type: ignore[arg-type]
        )

    if settings.llm_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(  # type: ignore[return-value]
            model=settings.llm_model,  # type: ignore[call-arg]
            temperature=0,
            api_key=settings.anthropic_api_key or None,  # type: ignore[arg-type]
        )

    raise ValueError(
        f"Unknown LLM provider '{settings.llm_provider}'. Supported: 'openai', 'anthropic'."
    )


def format_citations(docs: list[Document]) -> str:
    """Render a human-readable citation block from a list of source documents."""
    if not docs:
        return ""
    lines = [
        f"  • {doc.metadata.get('file', '?')}, page {doc.metadata.get('page', '?')}" for doc in docs
    ]
    return "Sources:\n" + "\n".join(lines)


def make_retrieve_context_tool(store: VectorStoreAdapter) -> object:
    """Build a LangChain retrieval tool bound to the given vector store."""

    @tool(response_format="content_and_artifact")  # type: ignore[misc]
    def retrieve_context(query: str) -> tuple[str, list[Document]]:
        """Retrieve relevant passages from the indexed document to help answer a query."""
        retrieved_docs = store.similarity_search(query, k=4)
        serialized = "\n\n".join(
            f"Source: {doc.metadata}\nContent: {doc.page_content}" for doc in retrieved_docs
        )
        return serialized, retrieved_docs

    return retrieve_context


def get_chat_agent(store: VectorStoreAdapter) -> Runnable:  # type: ignore[type-arg]
    """Assemble a LangChain agent with a retrieval tool and citation system prompt."""
    from langchain.agents import create_agent

    model = get_chat_model()
    retrieve_tool = make_retrieve_context_tool(store)
    return create_agent(  # type: ignore[return-value]
        model,
        [retrieve_tool],  # type: ignore[list-item]
        system_prompt=(
            "You are a helpful assistant. Use the retrieval tool to ground your answers "
            "in the indexed document. Always cite the source file and page number."
        ),
    )


def run_cli_chat(store: VectorStoreAdapter) -> None:
    """Run an interactive streaming chat session in the terminal."""
    if store.count() == 0:
        print("Vector store is empty. Index a document first:\n  pdf-rag index <path>")
        return

    agent = get_chat_agent(store)  # type: ignore[assignment]

    print("Ask me anything about the indexed document. Type 'exit' to quit.\n")
    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye")
            break
        if not user_input:
            continue

        for step in agent.stream(  # type: ignore[union-attr]
            {"messages": [{"role": "user", "content": user_input}]},
            stream_mode="values",
        ):
            step["messages"][-1].pretty_print()  # type: ignore[index,union-attr]
