"""Desktop through the system's own commands."""
from __future__ import annotations

import platform
import subprocess
from pathlib import Path

from wildintel_publisher.modules.products.domain.ports import Desktop

OPENERS = {"Darwin": "open", "Windows": "explorer"}


class SystemDesktop(Desktop):
    def open_folder(self, path: Path) -> None:
        if not path.is_dir():
            raise FileNotFoundError(f"{path} is not a directory.")
        subprocess.Popen([OPENERS.get(platform.system(), "xdg-open"), str(path)], start_new_session=True)
