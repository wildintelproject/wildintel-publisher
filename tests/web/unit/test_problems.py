"""The errors of the web API as problem details (RFC 9457)."""
import ast
import doctest
import importlib
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from wildintel_publisher.entrypoints.api import problems
from wildintel_publisher.shared import errors

ROOT = Path(__file__).resolve().parents[3]
DOCS_PAGE = ROOT / "docs" / "errors.md"
SOURCES = ROOT / "src" / "wildintel_publisher"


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


# The base of the app's errors, which is never raised itself, and the stop of a run, which no request sees.
# ReleasesUnavailable never leaves its use case, which answers that it could not be found out.
WITHOUT_KIND = {"PublisherError", "Cancelled", "ReleasesUnavailable"}


def _errors_of_the_app() -> list[type[BaseException]]:
    """Every exception class the package declares, wherever it is declared."""
    found = []
    for path in sorted(SOURCES.rglob("*.py")):
        names = [n.name for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.ClassDef)]
        if not names:
            continue
        module = importlib.import_module(".".join(path.relative_to(SOURCES.parent).with_suffix("").parts))
        found += [c for c in (getattr(module, name) for name in names) if issubclass(c, BaseException)]
    return found


@pytest.mark.parametrize("cls", [c for c in _errors_of_the_app() if c.__name__ not in WITHOUT_KIND], ids=lambda c: c.__name__)
def test_every_error_of_the_app_has_a_kind(cls):
    assert problems.kind_of(cls("x")) is not None


def test_a_report_asked_in_an_unknown_format_says_its_kind():
    from wildintel_publisher.entrypoints.api.reports import _http
    from wildintel_publisher.modules.reports.domain.ports import BadFormat

    def refused():
        raise BadFormat("No such format.")

    with pytest.raises(HTTPException) as answered:
        _http(refused)

    assert answered.value.status_code == 400 and problems.kind_of(answered.value.__cause__).slug == "invalid-value"


@pytest.mark.parametrize("path, body", [
    ("/api/zenodo/publish", {"token": "SECRET-123"}), ("/api/trapper/download", {"password": "SECRET-123"})])
def test_a_request_that_is_not_valid_does_not_answer_what_was_sent(path, body):
    from wildintel_publisher.web.main import app

    answer = TestClient(app, base_url="http://127.0.0.1").post(path, json=body)

    assert answer.status_code == 422 and "SECRET-123" not in answer.text
    assert {key for error in answer.json()["errors"] for key in error} == {"type", "loc", "msg"}


def test_a_value_that_json_cannot_say_is_refused_not_failed():
    from wildintel_publisher.web.main import app

    client = TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)

    answer = client.post("/api/trapper/test-connection", content=b'{"url": NaN}', headers={"content-type": "application/json"})

    assert answer.status_code == 422


def _app_raising(exc: Exception) -> TestClient:
    app = FastAPI()
    problems.install(app)

    @app.get("/x")
    def x() -> dict:
        raise exc

    return TestClient(app)


def test_an_answer_that_has_no_body_has_none():
    answer = _app_raising(HTTPException(304)).get("/x")

    assert answer.status_code == 304 and answer.content == b""


def test_the_headers_of_an_http_exception_are_kept():
    assert _app_raising(HTTPException(429, "Wait.", headers={"Retry-After": "5"})).get("/x").headers["retry-after"] == "5"


def test_a_server_error_with_no_kind_of_its_own_is_of_the_kind_server_error():
    assert _app_raising(HTTPException(503, "Down.")).get("/x").json()["type"] == problems.SERVER_ERROR.type


def test_a_structured_detail_gives_its_message_and_its_members_but_never_what_was_sent():
    detail = {"message": "Too short.", "field": "title", "errors": [{"type": "t", "loc": ["a"], "msg": "m", "input": "SECRET"}]}

    body = _app_raising(HTTPException(422, detail)).get("/x").json()

    assert (body["detail"], body["field"], body["errors"]) == ("Too short.", "title", [{"type": "t", "loc": ["a"], "msg": "m"}])


def test_the_media_type_is_moved_only_where_the_problem_is_said_and_a_route_keeps_its_own():
    ref = {"schema": {"$ref": "#/components/schemas/Problem"}}
    other = {"schema": {"$ref": "#/components/schemas/Other"}}
    own = {"schema": {"type": "object"}}
    schema = {"paths": {"/x": {"summary": "x", "get": {"responses": {
        "200": {"content": {"application/json": other}}, "404": {"description": "no content"},
        "422": {"content": {"application/json": ref}},
        "409": {"content": {"application/json": ref, "application/problem+json": own}}}}}}}

    done = problems._as_problem_media(schema)["paths"]["/x"]["get"]["responses"]

    assert list(done["200"]["content"]) == ["application/json"]
    assert done["422"]["content"] == {"application/problem+json": ref}
    assert done["409"]["content"] == {"application/problem+json": own}


def test_the_examples_of_the_module_hold():
    result = doctest.testmod(problems)

    assert result.attempted > 0 and result.failed == 0
