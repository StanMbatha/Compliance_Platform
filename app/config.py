"""
app/config.py

Single source of truth for application configuration.

Nothing else in the app should call os.environ directly or hardcode a
database path — everything imports `settings` from this file. That way,
when we move to PostgreSQL in Phase 31, only this file changes.
"""

import os
from pathlib import Path

# Root of the whole project (the folder containing this app/ package)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """
    Minimal .env loader — no extra dependency needed for something this
    simple. Reads KEY=VALUE lines and puts them into os.environ if the
    key isn't already set (so real environment variables always win).
    """
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    """Resolved application settings, read once at import time."""

    def __init__(self) -> None:
        self.app_env: str = os.environ.get("APP_ENV", "development")

        db_path_str = os.environ.get("DATABASE_PATH", "data/compliance.db")
        self.database_path: Path = (PROJECT_ROOT / db_path_str).resolve()

        # Make sure the data/ folder exists before anything tries to
        # open a database connection there.
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        self.database_url: str = f"sqlite:///{self.database_path}"

        self.sql_echo: bool = os.environ.get("SQL_ECHO", "False").lower() in (
            "1",
            "true",
            "yes",
        )

        self.logs_dir: Path = PROJECT_ROOT / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()