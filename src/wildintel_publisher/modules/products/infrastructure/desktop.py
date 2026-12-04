"""Desktop through the system's own commands."""
from __future__ import annotations

import platform
import subprocess
from pathlib import Path

from wildintel_publisher.modules.products.domain.ports import Desktop

OPENERS = {"Darwin": "open", "Windows": "explorer"}


class SystemDesktop(Desktop):
    """Desktop through the command each system opens a folder with."""

    def open_folder(self, path: Path) -> None:
        """Opens it without waiting for the file manager.

        Raises:
            FileNotFoundError: it is not a directory.
        """
        if not path.is_dir():
            raise FileNotFoundError(f"{path} is not a directory.")
        subprocess.Popen([OPENERS.get(platform.system(), "xdg-open"), str(path)], start_new_session=True)
