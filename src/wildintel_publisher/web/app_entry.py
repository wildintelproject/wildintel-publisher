"""Entry point when running as a bundled executable (PyInstaller): with no
arguments, the web app; with any, the command-line app — one executable for
both (`wildintel-publisher trapper --help`)."""
import logging
import socket
import sys
import threading
import time
import webbrowser

import uvicorn

PORT_SCAN_SPAN = 100  # nº de puertos a probar a partir de settings.port si está ocupado
BROWSER_WAIT_SECONDS = 60


def _find_free_port(start: int, end: int) -> int:
    """The first free port of this computer in a range.

    Args:
        start: First port tried.
        end: Last one.

    Returns:
        The port.

    Raises:
        RuntimeError: none is free.
    """
    for port in range(start, end + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            # So that a port just left is free again. Not on Windows, where it also takes one another process holds.
            if sys.platform != "win32":
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"No hay ningún puerto libre entre {start} y {end}")


def _wait_until_listening(port: int, timeout: float = BROWSER_WAIT_SECONDS) -> bool:
    """Waits until something answers on a port.

    Args:
        port: The port.
        timeout: Seconds to wait at most.

    Returns:
        Whether it answered in time.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def _open_browser(port: int, url: str) -> None:
    # Not after a fixed time: a first start may take long, and the browser would show a connection error.
    """Opens the app in the browser once it listens: a first start may take long.

    Args:
        port: Where it listens.
        url: The address to open.
    """
    _wait_until_listening(port)
    webbrowser.open(url)


def _serve() -> None:
    # Imported here: the web app sets up the log for itself — the
    # command-line app, its own way.
    """Starts the web app on a free port and opens it in the browser, with a token only that browser gets."""
    from wildintel_publisher.web import access
    from wildintel_publisher.web.main import app
    from wildintel_publisher.web.settings import settings

    port = _find_free_port(settings.port, settings.port + PORT_SCAN_SPAN - 1)
    # The API answers only the browser the app opens (see web.access): the token goes in the address it opens, once.
    token = access.new_token()
    access.use_token(token)
    logging.getLogger("uvicorn.access").addFilter(access.HideToken())
    url = f"http://127.0.0.1:{port}/?token={token}"
    print(f"Servidor en http://127.0.0.1:{port} — ábrelo en {url}", flush=True)
    threading.Thread(target=_open_browser, args=(port, url), daemon=True).start()
    # log_config=None: uvicorn's loggers go through the app's own handlers
    # (console + log file, see wildintel_publisher.shared.logging_setup), at its level.
    uvicorn.run(app, host="127.0.0.1", port=port, log_config=None, log_level=None)


if __name__ == "__main__":
    if sys.argv[1:]:
        from wildintel_publisher.entrypoints.cli.app import app as cli_app

        cli_app()
    else:
        _serve()
