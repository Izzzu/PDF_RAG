# Universal PDF Chat Pipeline — Implementation Plan

## Context

The project is a PDF RAG (Retrieval-Augmented Generation) pipeline that currently works as a single flat `main.py` script. It can ingest a PDF, chunk it via Markdown header splitting, store embeddings in Chroma, and run a streaming CLI chat via LangChain + GPT-4o-mini. The goal is to refactor this into a proper, reusable package architecture with a config layer, multi-provider support (OpenAI + Claude), multi-document-type ingestion, a FastAPI HTTP layer, and a test suite.

---

## Decisions

| Question | Decision | Reason |
|---|---|---|
| FastAPI vs Streamlit | **FastAPI** | Reusable across clients; testable; Streamlit can be thin v2 client |
| Pinecone | **Defer to v2** | Define the interface now; Pinecone stub reserved; zero changes later |
| Claude in v1 | **Yes** | One config field + `langchain-anthropic`; validates multi-provider design |

---

## Target File Structure

```
pdf_rag/
├── pyproject.toml          (modified)
├── .env.example            (new)
├── .gitignore              (modified)
├── README.md               (new)
├── Makefile                (new)
├── src/
│   └── pdf_rag/
│       ├── __init__.py     (new — empty)
│       ├── settings.py     (new)
│       ├── ingest.py       (migrated + extended from main.py)
│       ├── stores.py       (new)
│       ├── chat.py         (migrated + extended from main.py)
│       ├── api.py          (new)
│       └── cli.py          (new — replaces argparse)
├── tests/
│   ├── __init__.py         (new — empty)
│   ├── conftest.py         (new)
│   ├── test_ingest.py      (new)
│   ├── test_chat.py        (new)
│   └── test_api.py         (new)
└── data/
    └── giulietta.pdf       (unchanged)
```

`main.py` is deleted after migration is verified end-to-end.

---

## Execution Order

Steps must be done in dependency order:

```
1.1 pyproject.toml
└── 1.2 src/pdf_rag/__init__.py
└── 1.3 .env.example
└── 1.4 .gitignore update
    └── 2.1 settings.py
        └── 4.1 stores.py
            ├── 3.1 ingest.py
            └── 5.1 chat.py
                ├── 6.1 cli.py
                └── 7.1 api.py
                    └── 8.x tests/
                        └── 9.x Makefile + README
                            └── 10.x delete main.py
```

---

## Step-by-Step Implementation

### Phase 1 — Project Skeleton

**Step 1.1 — `pyproject.toml`**

- Add `[build-system]` with `hatchling`
- Add `[tool.hatch.build.targets.wheel] packages = ["src/pdf_rag"]`
- Add entry point: `pdf-rag = "pdf_rag.cli:app"`
- Add new dependencies:
  - `pydantic-settings>=2.3.0`
  - `fastapi>=0.115.0`
  - `langchain-anthropic>=0.3.0`
  - `typer>=0.12.0`
  - `uvicorn>=0.30.0`
  - `python-multipart>=0.0.9`
- Add `[project.optional-dependencies] dev` with: `httpx>=0.27.0`, `pytest>=8.0.0`, `pytest-asyncio>=0.23.0`, `ruff>=0.4.0`, `pyright>=1.1.407`
- Move `pyright` from main deps to dev
- Remove `dotenv>=0.9.9` (keep `python-dotenv`)
- Add `[tool.pyright]` config with **strict mode**:
  ```toml
  [tool.pyright]
  include = ["src", "tests"]
  pythonVersion = "3.13"
  typeCheckingMode = "strict"
  reportMissingImports = "error"
  reportMissingTypeStubs = "warning"
  ```
  All source code in `src/pdf_rag/` must pass pyright strict with no errors. This means: explicit return types on all public functions, no implicit `Any`, typed `TypedDict`/`Protocol` for all data shapes, and `cast()` or `assert isinstance()` where type narrowing is needed.

**Step 1.2 — `src/pdf_rag/__init__.py`** — empty file

**Step 1.3 — `.env.example`**
```
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
PDF_RAG_LLM_PROVIDER=openai
PDF_RAG_LLM_MODEL=gpt-4o-mini
PDF_RAG_EMBEDDING_PROVIDER=openai
PDF_RAG_EMBEDDING_MODEL=text-embedding-3-small
PDF_RAG_VECTOR_STORE=chroma
PDF_RAG_CHROMA_DIR=embeddings
PDF_RAG_CHROMA_COLLECTION=chroma_docs
PDF_RAG_INGEST_BATCH_SIZE=100
PDF_RAG_API_TOKEN=changeme
```

**Step 1.4 — `.gitignore`** — append: `embeddings/`, `*.sqlite3`, `.ruff_cache/`, `dist/`, `*.egg-info/`

---

### Phase 2 — Config Layer

**Step 2.1 — `src/pdf_rag/settings.py`**

```python
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PDF_RAG_", env_file=".env", populate_by_name=True
    )
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"
    vector_store: str = "chroma"
    chroma_dir: str = "embeddings"
    chroma_collection: str = "chroma_docs"
    ingest_batch_size: int = 100
    api_token: str = "changeme"
    openai_api_key: str = Field("", validation_alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field("", validation_alias="ANTHROPIC_API_KEY")

settings = Settings()
```

Defaults match existing live Chroma DB → no forced reindex on first run.

---

### Phase 3 — Ingestion Pipeline

**Step 3.1 — `src/pdf_rag/ingest.py`** (migrated + extended from `main.py`)

- `DocumentChunkMetadata(TypedDict)` — fields: `file`, `page`, `chunk_index`, `source_type`
- `_normalize_bold_headers(text: str) -> str` — moved from `main.py` (was `normalize_bold_headers_to_h3`)
- `_detect_sections(text: str) -> Iterator[str]` — moved from `main.py` (was `detect_sections`)
- `load_document(path: Path) -> str` — new dispatcher:
  - `.pdf` → `pymupdf4llm.to_markdown(page_chunks=True)` + join pages
  - `.md` / `.txt` → `path.read_text()`
  - other → raise `ValueError`
- `chunk_document(path: Path) -> Iterator[Document]` — replaces `chunk_pdf()`; adds `chunk_index` counter and `source_type` to metadata
- `ingest_document(path: Path, batch_size: int | None = None) -> int` — replaces `index_pdf()`; uses `settings.ingest_batch_size` if `batch_size` is None; calls `get_vector_store()` from `stores.py`

---

### Phase 4 — Vector Store Abstraction

**Step 4.1 — `src/pdf_rag/stores.py`**

```python
@runtime_checkable
class VectorStoreAdapter(Protocol):
    def add_documents(self, docs: list[Document]) -> None: ...
    def similarity_search(self, query: str, k: int = 4) -> list[Document]: ...
    def count(self) -> int: ...
    def delete_collection(self) -> None: ...
```

- `ChromaAdapter` — wraps `langchain_chroma.Chroma`; builds embedding function from `settings.embedding_provider`:
  - `"openai"` → `OpenAIEmbeddings(model=settings.embedding_model)`
  - `"huggingface"` → `HuggingFaceEmbeddings(model_name=settings.embedding_model)`
  - `count()` via `self._store._collection.count()`
  - `delete_collection()` calls Chroma's delete method
- `get_vector_store() -> VectorStoreAdapter` — factory; `"chroma"` → `ChromaAdapter()`; Pinecone left as commented stub for v2

---

### Phase 5 — Chat / Retrieval

**Step 5.1 — `src/pdf_rag/chat.py`** (migrated + extended from `main.py`)

- `get_chat_model()` — lazy imports to avoid requiring unused API keys:
  ```python
  if settings.llm_provider == "openai":
      from langchain_openai import ChatOpenAI
      return ChatOpenAI(model=settings.llm_model, temperature=0)
  if settings.llm_provider == "anthropic":
      from langchain_anthropic import ChatAnthropic
      return ChatAnthropic(model=settings.llm_model, temperature=0)
  ```
- `make_retrieve_context_tool(store: VectorStoreAdapter)` — takes store as parameter (not created internally) for testability; otherwise identical to `main.py`
- `get_chat_agent(store: VectorStoreAdapter)` — assembles agent with citation system prompt
- `format_citations(docs: list[Document]) -> str` — renders `Source: {file}, page {page}` lines
- `run_cli_chat(store: VectorStoreAdapter)` — interactive streaming loop extracted from `main.py`

---

### Phase 6 — CLI

**Step 6.1 — `src/pdf_rag/cli.py`** (replaces `argparse` in `main.py`)

Typer app with three commands:

```python
app = typer.Typer(name="pdf-rag")

@app.command()
def index(path: Path, batch_size: Optional[int] = None): ...

@app.command()
def chat(): ...

@app.command()
def admin(action: str, path: Optional[Path] = None):
    # action: "list" | "purge" | "reindex"
    # list  → print collection name + count
    # purge → store.delete_collection()
    # reindex → purge then ingest_document(path)
```

---

### Phase 7 — FastAPI Layer

**Step 7.1 — `src/pdf_rag/api.py`**

Static bearer token auth dependency:
```python
def verify_token(creds: HTTPAuthorizationCredentials = Depends(security)):
    if creds.credentials != settings.api_token:
        raise HTTPException(status_code=401)
```

Endpoints (all behind `verify_token`):

| Method | Path | Body / Params | Response |
|---|---|---|---|
| `POST` | `/ingest` | Multipart `file` (PDF/MD/TXT, max 50 MB) | `{"chunks": int, "file": str}` |
| `POST` | `/chat` | `{"session_id": str, "message": str}` | `{"answer": str, "sources": list[str]}` |
| `GET` | `/collections` | — | `{"collection": str, "chunks": int}` |
| `DELETE` | `/collections` | — | `{"status": "purged"}` |

Per-session memory: in-process `dict[session_id, list[BaseMessage]]` — ephemeral, documented as v2 upgrade path (Redis/SQLite).

Run with: `uvicorn pdf_rag.api:app --reload`

---

### Phase 8 — Tests

**`tests/conftest.py`**
- `tiny_pdf(tmp_path)` — creates a synthetic single-page PDF via `pymupdf` with a `## Section One\nHello world.` body
- `mock_store` — in-memory `VectorStoreAdapter` (plain list) for isolated unit tests

**`tests/test_ingest.py`**
- `test_chunk_document_yields_docs` — asserts chunks have `metadata["file"]` and `metadata["page"]`
- `test_chunk_markdown` — passes `.md` file, checks non-empty output
- `test_ingest_writes_to_store` — patches `get_vector_store` → `mock_store`, asserts documents added

**`tests/test_chat.py`**
- `test_get_chat_model_openai` — dummy key set, asserts instance is `ChatOpenAI`
- `test_get_chat_model_anthropic` — same for `ChatAnthropic`
- `test_retrieve_tool_name` — asserts tool has `.name == "retrieve_context"`

**`tests/test_api.py`** (uses `httpx.AsyncClient` + FastAPI `app`)
- `test_ingest_requires_auth` — no token → 401
- `test_ingest_pdf` — valid token + `tiny_pdf`, patches `ingest_document` → 200 with `chunks > 0`
- `test_chat_returns_answer` — patched agent → `{"answer": ..., "sources": [...]}`
- `test_delete_collection` — DELETE `/collections` → `{"status": "purged"}`

---

### Phase 9 — Developer Tooling

**`Makefile`**
```makefile
install:    uv sync --all-extras
lint:       uv run ruff check src tests && uv run ruff format --check src tests
typecheck:  uv run pyright
test:       uv run pytest tests/ -v
run-api:    uv run uvicorn pdf_rag.api:app --reload --port 8000
```

**`README.md`** sections: Overview, Requirements, Setup (`cp .env.example .env` + `make install`), CLI usage, API usage (curl examples), Config reference table, Roadmap.

---

### Phase 10 — Cleanup

- Delete `main.py` after `uv run pdf-rag index data/giulietta.pdf` and `uv run pdf-rag chat` work end-to-end
- Existing `embeddings/` is compatible (defaults match collection name + model); document reindex steps for model changes in README

---

## Critical Files

- `main.py` — source of all existing logic; every function migrates directly
- `pyproject.toml` — must be updated first; all new deps + entry point land here
- `embeddings/` — existing live Chroma DB with collection `chroma_docs`, model `text-embedding-3-small`; Settings defaults must match exactly

---

## Out of Scope for v1

- Pinecone adapter (stub reserved in `stores.py`)
- Streaming HTTP responses from `/chat`
- Persistent session memory (Redis/SQLite)
- Streamlit UI
- JWT / OAuth authentication
- Async ingestion / task queue

---

## Verification

1. `make install` — no errors
2. `pdf-rag index data/giulietta.pdf` — prints chunk count, no errors
3. `pdf-rag chat` — interactive session answers questions about the PDF
4. `pdf-rag admin list` — prints collection name + count
5. `make run-api` then `curl -H "Authorization: Bearer changeme" -F "file=@data/giulietta.pdf" http://localhost:8000/ingest`
6. `curl -H "Authorization: Bearer changeme" -H "Content-Type: application/json" -d '{"session_id":"s1","message":"What is this document about?"}' http://localhost:8000/chat`
7. `make test` — all tests pass
8. `make lint && make typecheck` — no errors
