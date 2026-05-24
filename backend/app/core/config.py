from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    APP_NAME: str = "Apollo Ad Space Agentic AI"
    APP_ENV: str = "development"

    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    FRONTEND_ORIGIN: str = "http://localhost:5173"

    APOLLO_API_KEY: str
    APOLLO_BASE_URL: str = "https://api.apollo.io/api/v1"

    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o-mini"

    DEFAULT_MAX_COMPANIES: int = 10
    DEFAULT_MAX_CONTACTS_PER_COMPANY: int = 10
    MIN_LEAD_SCORE: int = 30

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()