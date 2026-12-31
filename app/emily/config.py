"""Server-side configuration. Everything comes from environment variables (.env).

Nothing in here is ever sent to the browser.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo


def _int(name: str, default: int, lo: int, hi: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        value = default
    return max(lo, min(hi, value))


def _text(name: str, default: str) -> str:
    """A text setting; empty in .env means the default."""
    return os.environ.get(name, "").strip() or default


@dataclass(frozen=True)
class Settings:
    model: str = field(default_factory=lambda: os.environ.get("EMILY_MODEL", "claude-haiku-5-5"))
    effort: str = field(default_factory=lambda: os.environ.get("EMILY_EFFORT", "low"))
    # Parents' area: reading worksheet images (rare, accuracy matters more than speed)
    analyse_model: str = field(default_factory=lambda: os.environ.get("EMILY_ANALYSE_MODEL", "claude-haiku-5-5"))
    # Level of conversation and grammar, once at the end of a session. Haiku tends to
    # underrate high levels; Sonnet costs about one cent per session.
    einschaetzung_model: str = field(default_factory=lambda: _text("EMILY_EINSCHAETZUNG_MODEL", "claude-sonnet-5-5"))
    pin_hash: str = field(default_factory=lambda: os.environ.get("EMILY_ELTERN_PIN_HASH", "").strip())
    max_tokens: int = field(default_factory=lambda: _int("EMILY_MAX_TOKENS", 200, 50, 4000))
    # "off" = no internal reasoning before answering (Haiku 5.5 accepts this at effort <= high;
    # Opus 5.5 rejects it, so set "on" there and raise max_tokens).
    thinking: str = field(default_factory=lambda: os.environ.get("EMILY_THINKING", "off"))
    # "default" = server-side refusal fallback routing, "off" = disabled (not available for Haiku 5.5)
    fallbacks: str = field(default_factory=lambda: os.environ.get("EMILY_FALLBACKS", "off"))
    # Language model provider: "claude" (default, EMILY is built and tested for it), "openai" or "ollama".
    # The parents can switch it in the parents' area. EMILY_MODEL and the settings above are for Claude.
    anbieter: str = field(default_factory=lambda: _text("EMILY_ANBIETER", "claude").lower())
    openai_url: str = field(default_factory=lambda: _text("EMILY_OPENAI_URL", "https://api.openai.com/v1"))
    openai_model: str = field(default_factory=lambda: _text("EMILY_OPENAI_MODEL", "gpt-5-mini"))
    # Ollama's OpenAI-compatible endpoint. Docker: the host computer (docker-compose.yml); Windows: this computer.
    ollama_url: str = field(default_factory=lambda: _text("EMILY_OLLAMA_URL", "http://localhost:11434/v1"))
    ollama_model: str = field(default_factory=lambda: _text("EMILY_OLLAMA_MODEL", "gemma3:12b"))
    stt_url: str = field(default_factory=lambda: os.environ.get("EMILY_STT_URL", "http://stt:9000"))
    tts_url: str = field(default_factory=lambda: os.environ.get("EMILY_TTS_URL", "http://tts:9001"))
    stt_default: str = field(default_factory=lambda: os.environ.get("STT_MODEL", "small"))
    max_audio_bytes: int = 4 * 1024 * 1024  # two minutes of speech (stt/server.py has the same limit)
    max_audio_seconds: int = 30  # one word or one sentence; in the conversation see stufen.antwort_grenze
    max_image_bytes: int = 4 * 1024 * 1024
    eltern_session_minutes: int = 15
    max_input_chars: int = 300  # one sentence; in the conversation see stufen.antwort_grenze
    max_visible_lines: int = 6
    min_seconds_between_messages: float = 3.0
    session_idle_minutes: int = field(default_factory=lambda: _int("EMILY_SESSION_IDLE_MIN", 10, 2, 240))
    max_history_messages: int = 40
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("EMILY_DATA_DIR", "/data")))
    prompt_file: Path = field(
        default_factory=lambda: Path(
            os.environ.get("EMILY_PROMPT_FILE",
                           str(Path(__file__).resolve().parent.parent / "prompt" / "systemprompt.txt"))
        )
    )
    static_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "static")
    # Written at build time from the .git folder (emily/version.py); missing in development.
    version_file: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "version.json")
    repo_url: str = field(default_factory=lambda: os.environ.get(
        "EMILY_REPO_URL", "https://github.com/thore81/emily").strip().rstrip("/"))
    default_daily_minutes: int = field(default_factory=lambda: _int("EMILY_DAILY_MINUTES", 15, 1, 30))
    tz: ZoneInfo = ZoneInfo("Europe/Berlin")
    cookie_secure: bool = field(default_factory=lambda: os.environ.get("EMILY_COOKIE_SECURE", "0") == "1")
    # Course updates: the course file in the public repository (empty = no update check).
    lehrplan_url: str = field(default_factory=lambda: os.environ.get(
        "EMILY_LEHRPLAN_URL", "https://raw.githubusercontent.com/thore81/emily/main/app/emily/lehrplaene.json").strip())
    feedback_url: str = field(default_factory=lambda: os.environ.get(
        "EMILY_FEEDBACK_URL", "https://github.com/thore81/emily/issues/new").strip())
    # Optional address for feedback by e-mail; only in the local .env, never in the repository.
    feedback_mail: str = field(default_factory=lambda: os.environ.get("EMILY_FEEDBACK_MAIL", "").strip())
    # Path prefix the app is served under ("/emily" in the container, "" in tests). See main.with_prefix.
    base_path: str = ""


def load_settings() -> Settings:
    return Settings()
