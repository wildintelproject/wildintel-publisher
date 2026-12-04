"""The app's logging: to the console and to a rotating log file in
the log folder of the system (folders.get_logs_dir()), at the level the settings page sets
(GENERAL.log_level) — changed on the fly when it's saved (apply_level).

WILDINTEL_PUBLISHER_LOG_LEVEL, when set, wins over the settings page:
handy for a one-off debugging session without touching settings.toml.

At DEBUG, the app logs each step of its work (each image uploaded to the
bucket, full tracebacks of errors); the libraries' own byte-level chatter
(httpcore, urllib3, boto…) stays at INFO."""
from __future__ import annotations

import logging
import os
import sys
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from wildintel_publisher.shared import folders

LEVELS = ("ERROR", "WARNING", "INFO", "DEBUG")
LOG_FORMAT = "%(asctime)s  %(levelname)-8s  %(threadName)-18s  %(name)s  %(message)s"
MAX_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 5
ENV_LEVEL = "WILDINTEL_PUBLISHER_LOG_LEVEL"

# Too chatty below INFO even when debugging the app.
_NOISY = (
    "httpcore", "httpx", "urllib3", "multipart", "python_multipart", "watchfiles", "asyncio", "PIL",
    "boto3", "botocore", "s3transfer",
)
# uvicorn's own loggers don't propagate to the root one: they get the
# file handler themselves.
_UVICORN = ("uvicorn", "uvicorn.access")

_MARK = "_wildintel_publisher"


def log_file() -> Path:
    return folders.get_logs_dir() / "wildintel-publisher.log"


def existing_log_file() -> Path | None:
    """The current log file, or None if nothing was logged to it yet."""
    path = log_file()
    return path if path.is_file() else None


def log_snapshot() -> tuple[str, bytes] | None:
    """The name of the current log file and what it holds now, or None if there is none.

    A copy and not the file: whatever serves it logs a line of its own, and a file that grows while it is sent no
    longer has the size announced.
    """
    path = existing_log_file()
    return None if path is None else (path.name, path.read_bytes())


def migrate_legacy_logs() -> None:
    """Moves the log files kept where they used to be (next to settings.toml) to the log folder of the system — the ones that are
    not there already; the old folder goes when it is empty."""
    old, new = folders.legacy_logs_dir(), folders.get_logs_dir()
    if not old.is_dir() or old.resolve() == new.resolve():
        return
    try:
        for entry in old.iterdir():
            if entry.is_file() and entry.name.startswith("wildintel-publisher.log") and not (new / entry.name).exists():
                new.mkdir(parents=True, exist_ok=True)
                entry.replace(new / entry.name)
        old.rmdir()
    except OSError:
        pass  # what stays is still there to be read


def env_override() -> str | None:
    """WILDINTEL_PUBLISHER_LOG_LEVEL's level, if it's set to one."""
    env = os.environ.get(ENV_LEVEL, "").strip().upper()
    return env if env in LEVELS else None


_settings_level: Callable[[], str] | None = None


def level_from(source: Callable[[], str]) -> None:
    """Where the settings page's level is read from — given by whoever has the settings (entrypoints.config)."""
    global _settings_level
    _settings_level = source


def effective_level() -> str:
    """The environment's level if set, else the settings page's."""
    if (env := env_override()) is not None:
        return env
    try:
        return _settings_level() if _settings_level else "INFO"
    except Exception:  # an unreadable settings.toml mustn't stop logging
        return "INFO"


class _HealthCheckFilter(logging.Filter):
    """Drops the access log's /api/health lines — the frontend polls it every
    10 s — unless debugging."""

    def filter(self, record: logging.LogRecord) -> bool:
        if logging.getLogger().isEnabledFor(logging.DEBUG):
            return True
        args = record.args if isinstance(record.args, tuple) else ()
        return not (len(args) >= 3 and str(args[2]).startswith("/api/health"))


def _ours(handler: logging.Handler) -> bool:
    return getattr(handler, _MARK, False)


def _mark(handler: logging.Handler) -> logging.Handler:
    setattr(handler, _MARK, True)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S"))
    return handler


def configure(level: str | None = None, *, console_level: str | None = None) -> None:
    """Sets the handlers up — once, however many times it's called — and the
    level. console_level, if given, raises the console's own threshold (the
    command-line app shows only warnings unless --verbose; its log file
    still gets everything at the level set)."""
    root = logging.getLogger()
    # A library calling logging.basicConfig() would add its own plain console
    # handler, printing every line a second time, unformatted.
    for handler in list(root.handlers):
        if type(handler) is logging.StreamHandler and not _ours(handler):
            root.removeHandler(handler)
    if not any(_ours(h) for h in root.handlers):
        console = _mark(logging.StreamHandler(sys.stderr))
        console._wildintel_console = True  # type: ignore[attr-defined]
        root.addHandler(console)
        try:
            migrate_legacy_logs()
            log_file().parent.mkdir(parents=True, exist_ok=True)
            file_handler = _mark(RotatingFileHandler(log_file(), maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT,
                                                     encoding="utf-8", delay=True))
        except OSError as exc:  # a read-only config folder: console only
            logging.getLogger(__name__).warning("Can't write the log file %s: %s", log_file(), exc)
        else:
            root.addHandler(file_handler)
            for name in _UVICORN:
                uvicorn_logger = logging.getLogger(name)
                if not uvicorn_logger.propagate:
                    uvicorn_logger.addHandler(file_handler)
        logging.getLogger("uvicorn.access").addFilter(_HealthCheckFilter())
    for handler in root.handlers:
        if getattr(handler, "_wildintel_console", False):
            handler.setLevel(console_level.upper() if console_level else logging.NOTSET)
    apply_level(level or effective_level())


def apply_level(level: str) -> None:
    """Changes the level on the fly (the settings page's Save)."""
    level = level.upper() if level.upper() in LEVELS else "INFO"
    logging.getLogger().setLevel(level)
    for name in _NOISY:
        logging.getLogger(name).setLevel(max(logging.getLevelName(level), logging.INFO))
    logging.getLogger(__name__).info("Log level: %s — log file: %s", level, log_file())


def debugging() -> bool:
    """Whether to log full tracebacks — logger.warning(..., exc_info=debugging())."""
    return logging.getLogger().isEnabledFor(logging.DEBUG)


def clear_log() -> int:
    """Deletes the log file and its rotated copies — closing the file first
    (Windows can't delete an open file); it's reopened on the next line
    logged. Returns how many files were deleted."""
    for handler in logging.getLogger().handlers:
        if _ours(handler) and isinstance(handler, RotatingFileHandler):
            handler.acquire()
            try:
                handler.close()
            finally:
                handler.release()
    path = log_file()
    deleted = 0
    for candidate in [path, *(path.with_name(f"{path.name}.{i}") for i in range(1, BACKUP_COUNT + 1))]:
        try:
            candidate.unlink()
            deleted += 1
        except FileNotFoundError:
            pass
    logging.getLogger(__name__).info("Log cleared (%d file(s) deleted)", deleted)
    return deleted
