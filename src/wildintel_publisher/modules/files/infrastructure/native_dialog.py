"""The operating system's own "choose a folder" dialog, for the directory
pickers of the web app — it runs on the same machine as the browser, so the
backend can open it (a web page can't: a browser never reveals the real path
of a folder the user picks). Each OS gets its own tool, none of them a
dependency of this project: zenity/kdialog on Linux, osascript on macOS,
PowerShell on Windows.

pick_directory returns None when the user cancels, and raises
NativeDialogUnavailable when there's nothing to open it with (a headless
server, a Linux without zenity/kdialog...) — the caller falls back to the
app's own in-page browser."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from wildintel_publisher.modules.files.domain.ports import NativeDialogUnavailable


def _start_dir(initial_path: str | None) -> Path | None:
    """Where the dialog starts.

    Args:
        initial_path: What was typed, or None.

    Returns:
        The nearest folder there is, or None to let the system decide.
    """
    if not initial_path:
        return None
    p = Path(initial_path).expanduser()
    while not p.is_dir():
        if p.parent == p:
            return None
        p = p.parent
    return p


def _applescript_string(value: str) -> str:
    r"""A text as a string of AppleScript.

    Args:
        value: The text.

    Returns:
        It, quoted and escaped.

    Examples:
        >>> print(_applescript_string('a "b"'))
        "a \"b\""
    """
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _zip_command(title: str, start: Path | None, ndjson: bool = False) -> list[str]:
    """The command that opens the file dialog of this system for a zip, or an NDJSON file too.

    Args:
        title: Title of the dialog.
        start: The folder it starts in, or None.
        ndjson: Whether an NDJSON file may be chosen too.

    Returns:
        The command.

    Raises:
        NativeDialogUnavailable: neither zenity nor kdialog on Linux.
    """
    kinds = ("zip", "ndjson") if ndjson else ("zip",)
    if sys.platform == "darwin":
        location = f" default location (POSIX file {_applescript_string(str(start))})" if start else ""
        types = ", ".join(f'"{k}"' for k in kinds)
        script = f'POSIX path of (choose file with prompt {_applescript_string(title)} of type {{{types}}}{location})'
        return ["osascript", "-e", script]
    if sys.platform == "win32":
        script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$d = New-Object System.Windows.Forms.OpenFileDialog; "
            f"$d.Title = '{title.replace(chr(39), chr(39) * 2)}'; "
            + ("$d.Filter = 'Zip or NDJSON files (*.zip;*.ndjson)|*.zip;*.ndjson'; " if ndjson else "$d.Filter = 'Zip files (*.zip)|*.zip'; ")
            + (f"$d.InitialDirectory = '{str(start).replace(chr(39), chr(39) * 2)}'; " if start else "")
            + "if ($d.ShowDialog() -eq 'OK') { [Console]::Out.Write($d.FileName) }"
        )
        return ["powershell", "-NoProfile", "-STA", "-Command", script]
    if shutil.which("zenity"):
        patterns = "*.zip *.ZIP *.ndjson *.NDJSON" if ndjson else "*.zip *.ZIP"
        command = ["zenity", "--file-selection", f"--title={title}", f"--file-filter={'Zip or NDJSON files' if ndjson else 'Zip files'} | {patterns}"]
        return command + [f"--filename={start}/"] if start else command
    if shutil.which("kdialog"):
        return ["kdialog", "--getopenfilename", str(start or "."), ("*.zip *.ZIP *.ndjson *.NDJSON|Zip or NDJSON files" if ndjson else "*.zip *.ZIP|Zip files"), "--title", title]
    raise NativeDialogUnavailable("Neither zenity nor kdialog is installed.")


def _command(title: str, start: Path | None) -> list[str]:
    """The command that opens the folder dialog of this system.

    Args:
        title: Title of the dialog.
        start: Where it starts, or None.

    Returns:
        The command.

    Raises:
        NativeDialogUnavailable: neither zenity nor kdialog on Linux.
    """
    if sys.platform == "darwin":
        location = f" default location (POSIX file {_applescript_string(str(start))})" if start else ""
        script = f"POSIX path of (choose folder with prompt {_applescript_string(title)}{location})"
        return ["osascript", "-e", script]
    if sys.platform == "win32":
        script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
            f"$d.Description = '{title.replace(chr(39), chr(39) * 2)}'; "
            + (f"$d.SelectedPath = '{str(start).replace(chr(39), chr(39) * 2)}'; " if start else "")
            +
            "if ($d.ShowDialog() -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }"
        )
        return ["powershell", "-NoProfile", "-STA", "-Command", script]
    if shutil.which("zenity"):
        command = ["zenity", "--file-selection", "--directory", f"--title={title}"]
        return command + [f"--filename={start}/"] if start else command
    if shutil.which("kdialog"):
        return ["kdialog", "--getexistingdirectory", str(start or "."), "--title", title]
    raise NativeDialogUnavailable("Neither zenity nor kdialog is installed.")


def pick_directory(initial_path: str | None = None, title: str = "Select the directory") -> str | None:
    """Shows the folder dialog, and waits until a folder is chosen or it is cancelled.

    Args:
        initial_path: Where to start.
        title: Its title.

    Returns:
        The folder, or None if cancelled.

    Raises:
        NativeDialogUnavailable: it can't be opened here.
    """
    return _ask(_command(title, _start_dir(initial_path)))


def pick_zip(initial_path: str | None = None, title: str = "Select the zip file", *, ndjson: bool = False) -> str | None:
    """Shows the file dialog for a zip, and waits until one is chosen or it is cancelled.

    Args:
        initial_path: Where to start: a folder, or a file in it.
        title: Its title.
        ndjson: Whether an NDJSON file may be chosen too.

    Returns:
        The file, or None if cancelled.

    Raises:
        NativeDialogUnavailable: it can't be opened here.
    """
    return _ask(_zip_command(title, _start_dir(initial_path), ndjson))


def _ask(command: list[str]) -> str | None:
    """Runs a dialog.

    Args:
        command: The command that opens it.

    Returns:
        What was chosen, or None if cancelled.

    Raises:
        NativeDialogUnavailable: the program is not there.
    """
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise NativeDialogUnavailable(str(exc)) from exc
    chosen = result.stdout.strip()
    if result.returncode != 0 or not chosen:
        return None  # cancelled
    # osascript ends a folder's path with "/".
    return chosen[:-1] if len(chosen) > 1 and chosen.endswith("/") else chosen


def open_directory(path: str) -> None:
    """Shows a folder in the file manager of this machine.

    Args:
        path: The folder.

    Raises:
        NativeDialogUnavailable: there is no file manager to open it with.
    """
    if sys.platform == "darwin":
        command = ["open", path]
    elif sys.platform.startswith("win"):
        command = ["explorer", path]
    else:
        command = ["xdg-open", path]
    try:
        subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError as exc:
        raise NativeDialogUnavailable(str(exc)) from exc
