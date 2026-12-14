from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",  # unknown variables in .env are skipped, not errors
    )

    # --- App ---
    app_name: str = "AI-Powered Customer Support Copilot"

    # --- Security ---
    app_env: str = "dev"   # "production" enforces API_KEY and hides the interactive docs
    api_key: str = ""

    # --- Database (SQLite) ---
    database_url: str = "sqlite:///./data/support.db"

    # --- OpenAI (embeddings now, optionally chat later) ---
    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimension: int = 1536

    # --- Other LLM keys (used in later phases) ---
    google_api_key: str = ""

    # --- Qdrant (cloud cluster) ---
    qdrant_url: str = Field(
        default="",
        validation_alias=AliasChoices("qdrant_url", "qdrant_cluster_endpoint"),
    )
    qdrant_api_key: str = ""
    qdrant_kb_collection: str = "support-kb"

    qdrant_memory_collection: str = "support-memory"
    memory_llm_model: str = "gpt-4o-mini"   # small model used to extract facts

    # --- Knowledge base files ---
    kb_dir: Path = PROJECT_ROOT / "data" / "kb"
    chat_model: str = "gpt-4o-mini"
    draft_model: str = "gpt-4o-mini"   # model that decides which tools to call


settings = Settings()