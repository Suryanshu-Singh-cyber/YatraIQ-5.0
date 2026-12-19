"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass, field


def _load_dotenv() -> None:
    """Load KEY=VALUE pairs from the project-root .env file without overriding real environment variables."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def _bool_env(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    app_name: str = "YatraIQ 5.0"
    api_host: str = field(default_factory=lambda: os.getenv("API_HOST", "127.0.0.1"))
    api_port: int = field(default_factory=lambda: int(os.getenv("API_PORT", "5050")))
    database_path: str = field(default_factory=lambda: os.getenv("DATABASE_PATH", "./yatraiq.db"))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "http://localhost:3005,http://127.0.0.1:3005").split(",")
            if o.strip()
        ]
    )
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    )
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "llama3.2:3b"))
    enable_ollama: bool = field(default_factory=lambda: _bool_env("ENABLE_OLLAMA", True))
    enable_bedrock: bool = field(default_factory=lambda: _bool_env("ENABLE_BEDROCK", False))
    bedrock_model_id: str = field(
        default_factory=lambda: os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20240620-v1:0")
    )
    # Sarvam AI: conversational chat, speech-to-text and text-to-speech
    sarvam_api_key: str = field(default_factory=lambda: os.getenv("SARVAM_API_KEY", "").strip())
    sarvam_base_url: str = field(
        default_factory=lambda: os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")
    )
    sarvam_chat_model: str = field(
        default_factory=lambda: os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b-conversations")
    )
    sarvam_stt_model: str = field(default_factory=lambda: os.getenv("SARVAM_STT_MODEL", "saaras:v4"))
    sarvam_tts_model: str = field(default_factory=lambda: os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"))
    sarvam_tts_speaker: str = field(default_factory=lambda: os.getenv("SARVAM_TTS_SPEAKER", "shubh"))
    sarvam_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("SARVAM_TIMEOUT_SECONDS", "25"))
    )
    open_meteo_base_url: str = field(
        default_factory=lambda: os.getenv("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")
    )
    weather_cache_seconds: int = field(
        default_factory=lambda: int(os.getenv("WEATHER_CACHE_SECONDS", "600"))
    )
    tesseract_cmd: str = field(default_factory=lambda: os.getenv("TESSERACT_CMD", ""))
    aws_mode: bool = field(default_factory=lambda: _bool_env("AWS_MODE", False))
    aws_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "ap-south-1"))
    dynamodb_table_name: str = field(default_factory=lambda: os.getenv("DYNAMODB_TABLE_NAME", "YatraIQState"))
    sns_alert_topic_arn: str = field(default_factory=lambda: os.getenv("SNS_ALERT_TOPIC_ARN", ""))
    dynamodb_endpoint_url: str = field(default_factory=lambda: os.getenv("DYNAMODB_ENDPOINT_URL", "").strip())
    max_upload_mb: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_MB", "5")))
    demo_mode: bool = field(default_factory=lambda: _bool_env("DEMO_MODE", True))
    public_demo_mode: bool = field(default_factory=lambda: _bool_env("PUBLIC_DEMO_MODE", False))


settings = Settings()
