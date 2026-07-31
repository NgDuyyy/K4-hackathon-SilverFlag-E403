from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # utf-8-sig (not utf-8): strips a leading BOM if the .env file has one, which
    # Windows editors (Notepad, PowerShell Out-File/Set-Content) commonly add. A
    # BOM on the first line silently renames the first key to "﻿OPENAI_API_KEY",
    # which pydantic-settings then fails to match -- openai_api_key reads as None
    # and the whole LLM tool-calling agent gets silently skipped for the deterministic
    # fallback, with no error anywhere.
    #
    # Absolute path (not ".env"): a relative path is resolved against the
    # process's current working directory at the moment Settings() runs, not
    # against this file's location. `uvicorn --reload` spawns the actual worker
    # as a subprocess whose cwd doesn't reliably match the shell it was launched
    # from -- under --reload this silently found no .env at all (same failure
    # mode as the BOM: openai_api_key reads as None, LLM agent never runs) even
    # though running the exact same command without --reload worked fine.
    # Anchoring to __file__ makes this correct regardless of launch context.
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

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
