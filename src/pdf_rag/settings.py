from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PDF_RAG_",
        env_file=".env",
        populate_by_name=True,
    )

    # LLM
    llm_provider: str = "openai"  # "openai" | "anthropic"
    llm_model: str = "gpt-4o-mini"

    # Embeddings
    embedding_provider: str = "openai"  # "openai" | "huggingface"
    embedding_model: str = "text-embedding-3-small"

    # Vector store
    vector_store: str = "chroma"  # "chroma" (pinecone in v2)
    chroma_dir: str = "embeddings"
    chroma_collection: str = "chroma_docs"

    # Ingestion
    ingest_batch_size: int = 100

    # API
    api_token: str = "changeme"

    # Provider API keys — read without the PDF_RAG_ prefix
    openai_api_key: str = Field("", validation_alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field("", validation_alias="ANTHROPIC_API_KEY")


settings = Settings()  # type: ignore[call-arg]  # validation_alias fields confuse pyright
