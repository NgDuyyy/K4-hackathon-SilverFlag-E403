import pytest

from app.config import get_settings


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "data" / "app.db"))
    monkeypatch.setenv("CHROMA_DIR", str(tmp_path / "data" / "chroma"))
    monkeypatch.setenv("LECTURES_DIR", str(tmp_path / "data" / "lectures"))
    # Setenv to "", not delenv: Settings.env_file points at an absolute path to
    # the real repo .env (needed so the app finds it regardless of process cwd,
    # e.g. under `uvicorn --reload`). Deleting the OS var only stops that one
    # source -- pydantic-settings still falls through to the real .env file
    # underneath and leaks its real key into "no API key" test scenarios. An
    # explicit env var (even empty) takes priority over the dotenv file, so it
    # actually blocks the fallthrough.
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
