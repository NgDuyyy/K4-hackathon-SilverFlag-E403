from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    data_dir: Path = Field(default=Path("data"))
    database_path: Path = Field(default=Path("data/app.db"))
    chroma_dir: Path = Field(default=Path("data/chroma"))
    lectures_dir: Path = Field(default=Path("data/lectures"))

    openai_api_key: str | None = Field(default=None)
    summary_model: str = Field(default="gpt-4o-mini")
    agent_model: str = Field(default="gpt-4o-mini")
    dependency_model: str = Field(default="gpt-4o")
    embedding_model: str = Field(default="text-embedding-3-small")
    vlm_provider: str = Field(default="openai")
    vlm_model: str = Field(default="gpt-4o")

    semantic_cache_threshold: float = Field(default=0.88)
    prompt_version: str = Field(default="summary_v1")
    default_top_k: int = Field(default=5)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.lectures_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
