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


def test_every_route_says_what_it_answers_or_answers_a_file():
    import ast
    from pathlib import Path

    import wildintel_publisher.entrypoints.api as api

    silent = []
    for path in Path(api.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            returns = ast.unparse(node.returns) if node.returns else ""
            for d in node.decorator_list:
                if not (isinstance(d, ast.Call) and ast.unparse(d.func).startswith("router.")):
                    continue
                model = {k.arg: ast.unparse(k.value) for k in d.keywords}.get("response_model")
                # A file, or a dataclass of the domain, which FastAPI reads from the annotation.
                if model in (None, "None") and returns not in ("Response", "FileResponse", "PreviousVersion"):
                    silent.append(f"{path.name}:{node.name}")
    assert not silent, f"Declare response_model for: {silent}"


def test_opening_a_folder_answers_that_it_did(tmp_path, monkeypatch):
    from wildintel_publisher.modules.files.infrastructure import native_dialog
    from wildintel_publisher.web.main import app

    monkeypatch.setattr(native_dialog, "open_directory", lambda path: None)

    response = TestClient(app).post("/api/fs/open-directory", json={"path": str(tmp_path)})

    assert response.status_code == 200, response.text
    assert response.json() == {"opened": True}


@pytest.mark.parametrize("path, file, extra", [
    ("/api/ai-model/card", "model.yaml", "weights"), ("/api/image-gallery/card", "gallery.yaml", "images")])
def test_the_card_of_a_folder_answers_what_its_schema_says(path, file, extra, tmp_path):
    from fastapi.testclient import TestClient

    from wildintel_publisher.web.main import app

    (tmp_path / file).write_text("title: A title\n", encoding="utf-8")

    response = TestClient(app, base_url="http://127.0.0.1").get(path, params={"path": str(tmp_path)})

    assert response.status_code == 200, response.text
    assert set(response.json()) == {"card", extra}
