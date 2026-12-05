"""
Application settings for the WildINTEL Publisher web backend.

Priority order (highest to lowest):
  1. Environment variables                 WILDINTEL_PUBLISHER_WEB_PORT=9000 uvicorn wildintel_publisher.web.main:app
  2. ~/.config/wildintel_publisher_web/.env   ← config del usuario
  3. <directorio de este módulo>/.env                    ← fallback junto al código

All fields have sensible defaults so the app works out of the box.

Example .env
------------
WILDINTEL_PUBLISHER_WEB_PORT=8767
WILDINTEL_PUBLISHER_WEB_LOG_LEVEL=INFO
WILDINTEL_PUBLISHER_WEB_CORS_ORIGINS=["http://localhost:5174","http://localhost:8767"]
"""
from pathlib import Path

from platformdirs import user_config_dir
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _env_files() -> tuple[Path, ...]:
    """Return .env search paths in ascending priority order.

    pydantic-settings applies files left-to-right, later files win,
    so the highest-priority location must come last.
    """
    module_dir = Path(__file__).parent
    config_dir = Path(user_config_dir("wildintel_publisher_web"))

    return (
        module_dir / ".env",    # prioridad más baja
        config_dir / ".env",    # prioridad más alta (sobrescribe la anterior)
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_files(),
        env_prefix="WILDINTEL_PUBLISHER_WEB_",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
    )

    # ── Server ────────────────────────────────────────────────────────────────
    port: int = 8767
    log_level: str = "INFO"

    # ── CORS ──────────────────────────────────────────────────────────────────
    cors_origins: list[str] = [
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost",
        "http://localhost:8767",
    ]

    # ── Access ────────────────────────────────────────────────────────────────
    # The names a request may say in its Host header (see web.access): this computer's, whatever the port.
    allowed_hosts: list[str] = ["127.0.0.1", "localhost", "[::1]"]

    # ── Validators ────────────────────────────────────────────────────────────
    @field_validator("log_level")
    @classmethod
    def _valid_log_level(cls, v: str) -> str:
        level = v.upper()
        if level not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
            raise ValueError(f"Invalid log level: {v!r}")
        return level


settings = Settings()


def configure_logging() -> None:
    """Console + log file, at the settings page's level (see
    wildintel_publisher.shared.logging_setup). `log_level` here is only uvicorn's
    own, in development (wpcli)."""
    from wildintel_publisher.shared import logging_setup

    logging_setup.configure()
