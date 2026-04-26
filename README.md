# PDF RAG

A universal pipeline that parses PDFs (and Markdown/text files) and exposes a conversational chat interface. The architecture is modular — any document type can plug in, and the LLM/vector-store backend is swappable via environment variables.

```
┌──────────────────────────────── INGESTION ─────────────────────────────────────┐
│                                                                                  │
│  ┌───────────┐   ┌────────────────────────────┐   ┌──────────────┐  ┌────────┐ │
│  │  PDF/MD/  │   │          ingest.py         │   │  stores.py   │  │Chroma  │ │
│  │   TXT     │──▶│  pymupdf4llm (+ OCR)       │──▶│ Embed Model  │─▶│  DB    │ │
│  └───────────┘   │  MarkdownHeaderSplitter    │   │ OpenAI / HF  │  │embed-  │ │
│                  │  bold → H3 promotion       │   └──────────────┘  │ dings/ │ │
│                  │  metadata per chunk:       │                      └────────┘ │
│                  │  file · page · chunk_index │                                 │
│                  │  source_type               │                                 │
│                  └────────────────────────────┘                                 │
└──────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────── QUERY / CHAT ──────────────────────────────────┐
│                                                                                  │
│  User query ──▶ ┌────────────────────────┐ ◀── Session history (in-memory)     │
│                 │    LangChain Agent     │                                      │
│                 │      (chat.py)         │                                      │
│                 └───────────┬────────────┘                                      │
│                             │ ① retrieve_context tool                           │
│               ┌─────────────▼─────────────┐                                    │
│               │  similarity_search(k=4)   │◀──── ChromaDB                      │
│               │  → docs + metadata        │                                    │
│               └─────────────┬─────────────┘                                    │
│                             │ ② generate answer                                 │
│               ┌─────────────▼─────────────┐                                    │
│               │        LLM Model          │                                    │
│               │   OpenAI  |  Anthropic    │                                    │
│               └─────────────┬─────────────┘                                    │
│                             ▼                                                   │
│               Answer  +  Citations (file, page)                                 │
└──────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────┐   ┌──────────────────────────────────────────────────┐
│         cli.py           │   │              api.py (FastAPI)                    │
│                          │   │                                                  │
│  pdf-rag index <path>    │   │  POST   /ingest      Bearer token · 50 MB cap   │
│  pdf-rag chat            │   │  POST   /chat        session_id · message        │
│  pdf-rag admin list      │   │  GET    /collections                             │
│  pdf-rag admin purge     │   │  DELETE /collections                             │
│  pdf-rag admin reindex   │   │                                                  │
└──────────────────────────┘   └──────────────────────────────────────────────────┘

                  ┌──────────────────────────────────────────┐
                  │              settings.py                 │
                  │      PDF_RAG_* env vars  ·  .env         │
                  │  llm_provider  ·  llm_model              │
                  │  embedding_provider  ·  embedding_model  │
                  │  vector_store  ·  chroma_dir             │
                  │  ingest_batch_size  ·  api_token         │
                  └──────────────────────────────────────────┘
```

## Requirements

- Python 3.13+
- [uv](https://github.com/astral-sh/uv)
- An OpenAI or Anthropic API key

Optional: Tesseract (for OCR on image-heavy PDFs)

## Setup

```bash
cp .env.example .env
# Fill in your API key(s) in .env
make install
```

## CLI Usage

**Index a document:**
```bash
pdf-rag index data/giulietta.pdf
pdf-rag index notes.md
pdf-rag index report.txt --batch-size 50
```

**Chat interactively:**
```bash
pdf-rag chat
```

**Admin commands:**
```bash
pdf-rag admin list             # show collection name and chunk count
pdf-rag admin purge            # delete all indexed chunks
pdf-rag admin reindex data/giulietta.pdf  # purge and re-index
```

## API Usage

Start the server:
```bash
make run-api
# or: uvicorn pdf_rag.api:app --reload --port 8000
```

The interactive docs are at `http://localhost:8000/docs`.

**Ingest a document:**
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Authorization: Bearer changeme" \
  -F "file=@data/giulietta.pdf"
# {"chunks": 870, "file": "giulietta.pdf"}
```

**Chat:**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer changeme" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "s1", "message": "What is this document about?"}'
# {"answer": "...", "sources": ["giulietta.pdf, page 1"]}
```

**Collection info:**
```bash
curl http://localhost:8000/collections \
  -H "Authorization: Bearer changeme"
# {"collection": "chroma_docs", "chunks": 870}
```

**Purge:**
```bash
curl -X DELETE http://localhost:8000/collections \
  -H "Authorization: Bearer changeme"
# {"status": "purged"}
```

## Configuration

All settings use the `PDF_RAG_` prefix. Copy `.env.example` to `.env` and edit:

| Variable | Default | Description |
|---|---|---|
| `PDF_RAG_LLM_PROVIDER` | `openai` | LLM backend: `openai` or `anthropic` |
| `PDF_RAG_LLM_MODEL` | `gpt-4o-mini` | Model name passed to the provider |
| `PDF_RAG_EMBEDDING_PROVIDER` | `openai` | Embedding backend: `openai` or `huggingface` |
| `PDF_RAG_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model name |
| `PDF_RAG_VECTOR_STORE` | `chroma` | Vector store backend (`chroma`) |
| `PDF_RAG_CHROMA_DIR` | `embeddings` | Local directory for Chroma persistence |
| `PDF_RAG_CHROMA_COLLECTION` | `chroma_docs` | Chroma collection name |
| `PDF_RAG_INGEST_BATCH_SIZE` | `100` | Chunks per upload batch |
| `PDF_RAG_API_TOKEN` | `changeme` | Bearer token for the FastAPI endpoints |
| `OPENAI_API_KEY` | — | Required when using the OpenAI provider |
| `ANTHROPIC_API_KEY` | — | Required when using the Anthropic provider |

## Running Tests

```bash
make test
```

## Linting and Type Checking

```bash
make lint       # ruff check + format check
make typecheck  # pyright strict
```

## Migrating Existing Data

The default settings (`chroma_docs` collection, `text-embedding-3-small` model, `embeddings/` directory) match the schema used by the original `main.py`. Existing indexed data is compatible — no reindex needed on first run.

If you change `PDF_RAG_EMBEDDING_MODEL` or `PDF_RAG_CHROMA_COLLECTION`, purge and rebuild:
```bash
pdf-rag admin reindex data/giulietta.pdf
```

## Roadmap (v2)

- Pinecone adapter (stub reserved in `stores.py`)
- Streaming HTTP responses from `/chat`
- Persistent session memory (Redis / SQLite)
- Streamlit UI (thin client over the FastAPI backend)
- JWT / OAuth authentication
- Async ingestion / background task queue
