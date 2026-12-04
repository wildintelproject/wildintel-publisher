"""The errors of the web API as problem details (RFC 9457)."""
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from wildintel_publisher.entrypoints.api import problems
from wildintel_publisher.shared import errors

DOCS_PAGE = Path(__file__).resolve().parents[3] / "docs" / "errors.md"


def _client() -> TestClient:
    app = FastAPI()
    problems.install(app)

    @app.get("/refused")
    def refused() -> None:
        try:
            raise errors.NotPrepared("Run upload first.")
        except RuntimeError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/plain")
    def plain() -> None:
        raise HTTPException(404, "Not here.")

    @app.get("/number")
    def number(size: int) -> int:
        return size

    @app.get("/broken")
    def broken() -> None:
        raise ZeroDivisionError("secret detail")

    return TestClient(app, raise_server_exceptions=False)


def test_a_refusal_says_its_kind_and_keeps_its_words():
    response = _client().get("/refused")

    assert response.headers["content-type"] == "application/problem+json"
    assert response.status_code == 400
    assert response.json() == {
        "type": problems.DOCS + "not-prepared", "title": "A step is missing", "status": 400,
        "detail": "Run upload first.", "instance": "/refused",
    }


def test_an_error_without_a_kind_is_about_blank():
    body = _client().get("/plain").json()

    assert (body["type"], body["title"], body["detail"]) == ("about:blank", "Not Found", "Not here.")


def test_a_request_that_does_not_match_its_schema_says_which_fields():
    body = _client().get("/number", params={"size": "big"}).json()

    assert body["status"] == 422 and body["type"].endswith("#invalid-request")
    assert body["detail"].startswith("size: ") and body["errors"]


def test_what_fails_unforeseen_does_not_tell_its_inside():
    response = _client().get("/broken")

    assert response.status_code == 500
    assert "secret detail" not in response.text and response.json()["type"].endswith("#server-error")


def test_the_web_app_answers_problems():
    # Here and not above: importing the app configures logging, which would change it for the tests collected after.
    from wildintel_publisher.web.main import app as web_app

    response = TestClient(web_app).get("/api/publish/no-such-task")

    assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.parametrize("kind", [*problems.KINDS.values(), *problems.OWN_KINDS], ids=lambda k: k.slug)
def test_every_kind_has_its_entry_in_the_documentation(kind):
    assert f"\n## {kind.slug}\n" in DOCS_PAGE.read_text(encoding="utf-8")


@pytest.mark.parametrize("cls", errors.PublisherError.__subclasses__(), ids=lambda c: c.__name__)
def test_every_error_of_the_app_has_a_kind(cls):
    assert problems.kind_of(cls("x")) is not None
