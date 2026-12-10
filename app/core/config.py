
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # API credentials
    GOOGLE_API_KEY: str = ""
    TAVILY_API_KEY: str = ""

    # LLM configuration
    LLM_PROVIDER: Literal["gemini", "openai"] = "gemini"
    LLM_MODEL: str = "gemini-3.5-flash-lite"

    # Embedding configuration
    EMBEDDING_PROVIDER: Literal["gemini", "openai"] = "gemini"
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIMENSIONS: int = Field(default=768, ge=128, le=3072)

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
