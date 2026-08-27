"""Configuración centralizada. Todo lo que cambia por proveedor o por
costo vive acá, para poder ajustar sin tocar el pipeline."""

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value else default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value else default


@dataclass
class Settings:
    # --- Claves de proveedores (dejar vacío hasta tener las propias) ---
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    deepgram_api_key: str = field(default_factory=lambda: os.getenv("DEEPGRAM_API_KEY", ""))
    cartesia_api_key: str = field(default_factory=lambda: os.getenv("CARTESIA_API_KEY", ""))
    daily_api_key: str = field(default_factory=lambda: os.getenv("DAILY_API_KEY", ""))

    # --- LLM: Haiku por defecto = respuesta rápida y barata, alcanza
    # de sobra para charlas cortas guiadas por system prompt + RAG ---
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "claude-haiku-4-5-20251001"))
    max_llm_output_tokens: int = field(default_factory=lambda: _env_int("MAX_LLM_OUTPUT_TOKENS", 120))
    llm_temperature: float = field(default_factory=lambda: _env_float("LLM_TEMPERATURE", 0.6))

    # --- Voz ---
    stt_model: str = field(default_factory=lambda: os.getenv("STT_MODEL", "nova-2"))
    stt_language: str = field(default_factory=lambda: os.getenv("STT_LANGUAGE", "es"))
    tts_voice_id: str = field(default_factory=lambda: os.getenv("TTS_VOICE_ID", ""))

    # --- Límites pensados para costo y para atención de un chico ---
    max_session_minutes: int = field(default_factory=lambda: _env_int("MAX_SESSION_MINUTES", 12))
    session_warning_seconds_left: int = field(default_factory=lambda: _env_int("SESSION_WARNING_SECONDS_LEFT", 60))
    max_history_turns: int = field(default_factory=lambda: _env_int("MAX_HISTORY_TURNS", 6))

    # --- Contenido educativo cargable ---
    lessons_dir: Path = field(default_factory=lambda: Path(os.getenv("LESSONS_DIR", str(BASE_DIR / "content" / "lessons"))))
    retrieval_top_k: int = field(default_factory=lambda: _env_int("RETRIEVAL_TOP_K", 2))
    max_context_chars: int = field(default_factory=lambda: _env_int("MAX_CONTEXT_CHARS", 600))

    # --- Rango de edad objetivo (afecta el tono del persona prompt) ---
    child_min_age: int = field(default_factory=lambda: _env_int("CHILD_MIN_AGE", 6))
    child_max_age: int = field(default_factory=lambda: _env_int("CHILD_MAX_AGE", 12))


settings = Settings()
