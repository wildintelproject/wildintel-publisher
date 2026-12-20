"""The web API still answers every address the frontend calls."""
import re
from pathlib import Path

FRONTEND_API = Path(__file__).resolve().parents[3] / "frontend" / "src" / "api.ts"


def test_every_address_the_frontend_calls_is_answered():
    from wildintel_publisher.web.main import app

    # A ``${…}`` cut short by the ``?`` of a query written inside it is the query: it goes.
    called = sorted({re.sub(r"\$\{[^}]*$", "", re.sub(r"\$\{[^}]+\}", "x", m))
                     for m in re.findall(r"['`](/api/[^'`?]+)", FRONTEND_API.read_text(encoding="utf-8"))})
    answered = [re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "/?$") for path in app.openapi()["paths"]]

    assert called and [c for c in called if not any(a.match(c) for a in answered)] == []
