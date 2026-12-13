"""What the OpenAPI promises about values, errors and files."""
from fastapi.testclient import TestClient


def _app():
    # Imported inside: importing the app sets up the log, which other tests read.
    from wildintel_publisher.web.main import app

    return app


def test_every_error_is_said_to_be_a_problem_detail():
    SCHEMA = _app().openapi()
    for path, operations in SCHEMA["paths"].items():
        for method, operation in operations.items():
            content = operation["responses"]["default"]["content"]
            assert content == {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}, (method, path)
            assert "422" not in operation["responses"], (method, path)
    assert "HTTPValidationError" not in SCHEMA["components"]["schemas"]


def test_an_error_has_the_shape_the_schema_says():
    app = _app()
    SCHEMA = app.openapi()
    answer = TestClient(app).post("/api/publish/start", json={})

    assert answer.status_code == 422 and answer.headers["content-type"] == "application/problem+json"
    assert set(answer.json()) <= set(SCHEMA["components"]["schemas"]["Problem"]["properties"])


def test_an_environment_that_does_not_exist_is_refused():
    answer = TestClient(_app()).post("/api/publish/start", json={
        "input_dir": "/x", "repos": [{"repo": "zenodo", "environment": "testing"}],
    })

    assert answer.status_code == 422 and "environment" in answer.json()["detail"]


def test_downloads_say_what_file_they_give():
    SCHEMA = _app().openapi()
    for path in ("/api/backup/download", "/api/camtrapdp/download", "/api/reports/{report_id}/download",
                 "/api/settings/configs/{config_id}/download", "/api/settings/log"):
        assert SCHEMA["paths"][path]["get"]["responses"]["200"]["content"], path
