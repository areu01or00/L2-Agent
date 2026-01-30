from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Ultravox
    ultravox_api_key: str = ""

    # OpenRouter (for planner)
    openrouter_api_key: str = ""

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/recruitment"

    # Application
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    base_url: str = "http://localhost:8000"

    # Interview settings
    default_flow: str = "screening"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    return Settings()
