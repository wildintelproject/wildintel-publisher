"""The settings of the web backend, which all have defaults.

In order of priority: the environment variables (``WILDINTEL_PUBLISHER_WEB_PORT=9000``), the ``.env`` of the user's config
folder (``wildintel_publisher_web``) and the ``.env`` beside this module.
"""
from pathlib import Path

from platformdirs import user_config_dir
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _env_files() -> tuple[Path, ...]:
    """The ``.env`` files read, the one that wins last.

    Returns:
        Their paths, there or not.
    """
    module_dir = Path(__file__).parent
    config_dir = Path(user_config_dir("wildintel_publisher_web"))

    return (
        module_dir / ".env",    # prioridad más baja
        config_dir / ".env",    # prioridad más alta (sobrescribe la anterior)
    )


class Settings(BaseSettings):
    """Port, log level, allowed origins and allowed hosts of the web backend."""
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
        """A level of logging, in capitals.

        Args:
            v: As written.

        Returns:
            It.

        Raises:
            ValueError: it is not one.
        """
        level = v.upper()
        if level not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
            raise ValueError(f"Invalid log level: {v!r}")
        return level


settings = Settings()


def configure_logging() -> None:
    """Sets up the log, to the console and to a file, at the level of the settings page.

    ``log_level`` of these settings is only that of uvicorn in development.
    """
    from wildintel_publisher.shared import logging_setup

    logging_setup.configure()
