"""The description of the API (/openapi.json, behind /docs) can be built."""
import pytest
from fastapi.testclient import TestClient


def test_the_api_describes_every_route():
    """An annotation FastAPI cannot resolve only shows here: the routes still answer, /openapi.json does not."""
    from wildintel_publisher.web.main import app

    paths = app.openapi()["paths"]

    assert "/api/publish/start" in paths
    assert "/api/settings" in {path.rstrip("/") for path in paths} or any(p.startswith("/api/settings/") for p in paths)


def test_the_file_the_frontend_types_come_from_is_up_to_date():
    from wildintel_publisher.web import openapi

    assert openapi.FILE.read_text(encoding="utf-8") == openapi.schema_text(), (
        "frontend/openapi.json is out of date: run `uv run python -m wildintel_publisher.web.openapi`, "
        "then `npm run api:types` in frontend/"
    )


@pytest.mark.parametrize("path, keys", [
    ("/api/health", {"status"}),
    ("/api/version", {"current"}),
    ("/api/version/check", {"current", "latest", "update_available", "release_url", "download_url", "error"}),
    ("/api/fs/browse", {"current", "parent", "dirs"}),
])
def test_a_typed_route_answers_every_key_of_its_schema(path, keys):
    from wildintel_publisher.web.main import app

    response = TestClient(app).get(path)

    assert response.status_code == 200, response.text
    assert set(response.json()) == keys


def test_a_report_kept_with_less_and_more_than_the_schema_is_answered_as_it_is():
    from wildintel_publisher.modules.reports.infrastructure.api_schemas import ReportAnswer

    kept = {"id": "x", "title": "Old", "added_later": 1}

    assert ReportAnswer.model_validate(kept).model_dump(exclude_unset=True) == kept
