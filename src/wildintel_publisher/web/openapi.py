"""The OpenAPI of the web API as a file the frontend generates its types from: `frontend/openapi.json`, kept in step with
the routes by a test, and `frontend/src/api.generated.ts`, made from it by `npm run api:types`.

    uv run python -m wildintel_publisher.web.openapi
"""
from __future__ import annotations

import json
from pathlib import Path

FILE = Path(__file__).resolve().parents[3] / "frontend" / "openapi.json"


def schema_text() -> str:
    """The OpenAPI of the app as JSON, the same every time.

    Keys sorted, two spaces of indentation and a final newline.

    Returns:
        The text.
    """
    from wildintel_publisher.web.main import app

    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write() -> Path:
    """Writes the OpenAPI where the frontend reads it.

    Returns:
        The file.
    """
    FILE.write_text(schema_text(), encoding="utf-8", newline="\n")  # the same bytes on every system: no CRLF on Windows
    return FILE


if __name__ == "__main__":
    print(write())
