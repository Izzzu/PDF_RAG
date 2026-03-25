from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, cast

from fastapi import Depends, FastAPI, HTTPException, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain_core.messages import BaseMessage, HumanMessage
from pydantic import BaseModel

from pdf_rag.chat import get_chat_agent
from pdf_rag.ingest import ingest_document
from pdf_rag.settings import settings
from pdf_rag.stores import get_vector_store

app = FastAPI(title="PDF RAG API", version="1.0.0")

_security = HTTPBearer()

# In-process session memory: session_id → message history
# Ephemeral — lost on restart. Persistent sessions (Redis/SQLite) are a v2 item.
sessions: dict[str, list[BaseMessage]] = {}

_MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB
_ALLOWED_SUFFIXES = {".pdf", ".md", ".txt"}


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def _verify_token(
    creds: HTTPAuthorizationCredentials = Depends(_security),
) -> None:
    if creds.credentials != settings.api_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bearer token.",
        )


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[str]


class IngestResponse(BaseModel):
    chunks: int
    file: str


class CollectionInfo(BaseModel):
    collection: str
    chunks: int


class StatusResponse(BaseModel):
    status: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.post("/ingest", response_model=IngestResponse, dependencies=[Depends(_verify_token)])
async def ingest(file: UploadFile) -> IngestResponse:
    """Upload a PDF, Markdown, or text file and index it into the vector store."""
    filename = file.filename or "upload"
    suffix = Path(filename).suffix.lower()

    if suffix not in _ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(_ALLOWED_SUFFIXES)}",
        )

    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the 50 MB limit ({len(content)} bytes).",
        )

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        chunks = ingest_document(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    return IngestResponse(chunks=chunks, file=filename)


@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(_verify_token)])
def chat(request: ChatRequest) -> ChatResponse:
    """Send a message and receive an answer grounded in the indexed documents."""
    store = get_vector_store()
    if store.count() == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vector store is empty. Ingest a document first via POST /ingest.",
        )

    history = sessions.setdefault(request.session_id, [])
    agent = get_chat_agent(store)

    raw_messages: list[dict[str, str]] = [
        {"role": m.type, "content": str(m.content)} for m in history
    ]
    raw_messages.append({"role": "user", "content": request.message})

    final_state: dict[str, Any] = {}
    for step in agent.stream({"messages": raw_messages}, stream_mode="values"):  # type: ignore[union-attr]
        final_state = cast(dict[str, Any], step)

    all_messages: list[Any] = cast(list[Any], final_state.get("messages", []))
    last_message = cast(BaseMessage, all_messages[-1])
    answer = str(last_message.content)

    # Persist turn in session history
    history.append(HumanMessage(content=request.message))
    history.append(last_message)

    # Extract cited source documents from artifact messages, if present
    source_docs = [m for m in all_messages if hasattr(m, "artifact") and m.artifact]
    sources = list(
        {
            f"{doc.metadata.get('file', '?')}, page {doc.metadata.get('page', '?')}"  # type: ignore[union-attr]
            for msg in source_docs
            for doc in (msg.artifact if isinstance(msg.artifact, list) else [])
        }
    )

    return ChatResponse(answer=answer, sources=sources)


@app.get("/collections", response_model=CollectionInfo, dependencies=[Depends(_verify_token)])
def get_collection() -> CollectionInfo:
    """Return the active collection name and its current chunk count."""
    store = get_vector_store()
    return CollectionInfo(collection=settings.chroma_collection, chunks=store.count())


@app.delete("/collections", response_model=StatusResponse, dependencies=[Depends(_verify_token)])
def delete_collection() -> StatusResponse:
    """Purge all documents from the active collection."""
    store = get_vector_store()
    store.delete_collection()
    get_vector_store.cache_clear()
    sessions.clear()
    return StatusResponse(status="purged")
