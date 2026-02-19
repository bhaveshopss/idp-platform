"""
Centralized configuration using environment variables.
Loads from .env file if present.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root or parent
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)


class Settings:
    """Simple settings class reading from environment variables."""

    @property
    def google_api_key(self) -> str:
        return os.getenv("GOOGLE_API_KEY", "")

    @property
    def gemini_model(self) -> str:
        return os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    @property
    def log_level(self) -> str:
        return os.getenv("LOG_LEVEL", "INFO")

    @property
    def app_host(self) -> str:
        return os.getenv("APP_HOST", "0.0.0.0")

    @property
    def app_port(self) -> int:
        return int(os.getenv("APP_PORT", "8000"))

    @property
    def cors_origins(self) -> str:
        return os.getenv("CORS_ORIGINS", "*")

    @property
    def llm_temperature(self) -> float:
        return float(os.getenv("LLM_TEMPERATURE", "0.1"))

    @property
    def llm_max_output_tokens(self) -> int:
        return int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "2048"))

    @property
    def runbook_dir(self) -> str:
        return os.getenv("RUNBOOK_DIR", str(Path(__file__).parent / "runbooks"))


settings = Settings()
