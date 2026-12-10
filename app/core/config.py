
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # API credentials
    OPENAI_API_KEY: str = ""
    TAVILY_API_KEY: str = ""

    # AI providers and models
    LLM_PROVIDER: str = "openai"
    LLM_MODEL: str = "gpt-4o-mini"

    EMBEDDING_PROVIDER: str = "openai"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 1536

    # Retrieval and storage backends
    VECTOR_BACKEND: Literal["faiss", "numpy"] = "numpy"
    MEMORY_BACKEND: Literal["sqlite", "chroma"] = "sqlite"

    # Storage paths
    DATA_DIR: Path = PROJECT_ROOT / "data"
    SQLITE_DB_PATH: Path = PROJECT_ROOT / "data" / "veritas_memory.db"
    CHROMA_DB_PATH: Path = PROJECT_ROOT / "data" / "chroma"
    FAISS_INDEX_PATH: Path = PROJECT_ROOT / "data" / "faiss.index"

    # Retrieval settings
    DOCUMENT_TOP_K: int = Field(default=5, ge=1, le=50)
    WEB_TOP_K: int = Field(default=3, ge=1, le=20)
    MEMORY_TOP_K: int = Field(default=5, ge=1, le=50)

    # Evidence verification
    VERIFICATION_THRESHOLD: float = Field(default=0.75, ge=0.0, le=1.0)
    MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    # Monitoring
    MONITORING_INTERVAL_MINUTES: int = Field(
        default=60, ge=1, le=10080
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


settings = Settings()
