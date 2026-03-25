from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(name="pdf-rag", help="Universal PDF / Markdown / Text RAG utility.")


@app.command()
def index(
    path: Path = typer.Argument(..., help="PDF, Markdown, or text file to index."),
    batch_size: Optional[int] = typer.Option(
        None, "--batch-size", "-b", help="Override the ingest batch size from settings."
    ),
) -> None:
    """Extract, chunk, and upload a document to the vector store."""
    if not path.exists():
        typer.echo(f"Error: file not found: {path}", err=True)
        raise typer.Exit(code=1)

    from pdf_rag.ingest import ingest_document
    from pdf_rag.settings import settings

    typer.echo(f"Indexing {path} …")
    total = ingest_document(path, batch_size=batch_size)
    typer.echo(
        f"Done. {total} chunks indexed into '{settings.chroma_collection}' at {settings.chroma_dir}/"
    )


@app.command()
def chat() -> None:
    """Start an interactive chat session against the indexed documents."""
    from pdf_rag.chat import run_cli_chat
    from pdf_rag.stores import get_vector_store

    run_cli_chat(get_vector_store())


@app.command()
def admin(
    action: str = typer.Argument(..., help="Action to run: list | purge | reindex"),
    path: Optional[Path] = typer.Argument(None, help="Document path — required for 'reindex'."),
) -> None:
    """Admin commands: list collection info, purge, or reindex a document."""
    from pdf_rag.ingest import ingest_document
    from pdf_rag.settings import settings
    from pdf_rag.stores import get_vector_store

    store = get_vector_store()

    if action == "list":
        typer.echo(f"Collection : {settings.chroma_collection}")
        typer.echo(f"Directory  : {settings.chroma_dir}/")
        typer.echo(f"Chunks     : {store.count()}")

    elif action == "purge":
        store.delete_collection()
        typer.echo(f"Collection '{settings.chroma_collection}' purged.")

    elif action == "reindex":
        if path is None:
            typer.echo("Error: 'reindex' requires a document path.", err=True)
            raise typer.Exit(code=1)
        if not path.exists():
            typer.echo(f"Error: file not found: {path}", err=True)
            raise typer.Exit(code=1)
        store.delete_collection()
        from pdf_rag.stores import get_vector_store as _gvs

        _gvs.cache_clear()
        total = ingest_document(path)
        typer.echo(f"Reindexed {total} chunks from {path}.")

    else:
        typer.echo(f"Error: unknown action '{action}'. Choose: list | purge | reindex", err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
