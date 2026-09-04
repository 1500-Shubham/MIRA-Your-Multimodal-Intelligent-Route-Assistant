# Typed contract over .env - every value is declared there, none here.
from pathlib import Path

from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

# puts every .env value into os.environ so LangSmith and friends configure themselves
load_dotenv(ROOT / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    google_api_key: str
    mira_chat_model: str

    # gemini-2.5 dynamic thinking returns empty candidates with tools bound, so the budget is pinned
    mira_thinking_budget: int
    mira_provider_mode: str
    mira_host: str
    mira_port: int
    mira_reload: bool
    mira_log_level: str
    mira_checkpoint_db: Path
    mira_flights_mcp_url: str

    # comma-separated origins the browser UI is served from
    mira_cors_origins: str

    # reported on /health - LangSmith itself reads os.environ, not these
    langsmith_tracing: bool
    langsmith_project: str

    # paths in .env are written relative to the repo root so they work from any cwd
    @field_validator("mira_checkpoint_db")
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        return value if value.is_absolute() else ROOT / value


settings = Settings()
