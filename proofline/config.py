"""All runtime settings. Model IDs live here (and in .env), never in code."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    telegram_bot_token: str = ""

    # Primary: Groq free tier. gpt-oss-120b is open-weight (Apache-2.0).
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_chat_model: str = "openai/gpt-oss-120b"
    groq_stt_model: str = "whisper-large-v3-turbo"

    # Fallback: Google AI Studio free tier via its OpenAI-compatible endpoint.
    gemini_api_key: str = ""
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    gemini_chat_model: str = "gemini-3.8-flash"

    db_path: str = "data/proofline.db"
    http_timeout_s: float = 60.0
    max_retries: int = 2
    max_audio_bytes: int = 20 * 1024 * 1024  # Telegram bots can only download files <= 20 MB
    max_transcript_chars: int = 12_000
    user_items_per_hour: int = 12  # protects the shared free-tier quota
    calibration_window: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
