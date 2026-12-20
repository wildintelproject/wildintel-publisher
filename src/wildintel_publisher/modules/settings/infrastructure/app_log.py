"""The app's log on disk."""
from __future__ import annotations

from wildintel_publisher.modules.settings.domain.ports import AppLog
from wildintel_publisher.shared import logging_setup


class FileAppLog(AppLog):
    """``AppLog`` over the log files the app writes."""

    def snapshot(self) -> tuple[str, bytes] | None:
        """See ``AppLog.snapshot``."""
        return logging_setup.log_snapshot()

    def clear(self) -> int:
        """See ``AppLog.clear``."""
        return logging_setup.clear_log()

    def apply_level(self) -> None:
        """See ``AppLog.apply_level``."""
        logging_setup.apply_level(logging_setup.effective_level())
