"""A session whose work is going is not touched: discarding it would take its folder from under it, and resuming it would
start a second fetch into the same folder."""
import pytest
from fastapi.testclient import TestClient

from wildintel_publisher.entrypoints.config import get_sessions_dir
from wildintel_publisher.entrypoints.wiring import build_sessions, sources


@pytest.mark.parametrize("statuses", ["_downloads", "_agouti_downloads", "_archive_fetches", "_clones"])
def test_a_session_with_a_fetch_going_is_kept(monkeypatch, statuses):
    # Imported here: it sets up the log, which at collection would take it from the tests of the command line.
    from wildintel_publisher.web.main import app

    task_id = f"going{statuses}".replace("_", "-")
    folder = get_sessions_dir() / task_id
    folder.mkdir(parents=True)
    monkeypatch.setitem(getattr(sources, statuses), task_id, {"status": "running", "path": None, "error": None})

    with TestClient(app) as client:
        refused = client.delete(f"/api/publish/sessions/{task_id}")
        assert refused.status_code == 409, refused.text
        assert refused.json()["type"].endswith("#already-running")
        assert folder.is_dir()

        getattr(sources, statuses)[task_id]["status"] = "error"
        assert client.delete(f"/api/publish/sessions/{task_id}").status_code == 200

    assert not folder.exists()


@pytest.mark.parametrize("statuses, source_type, route, body", [
    ("_downloads", "trapper", "/api/trapper/download/{}/resume",
     {"url": "https://trapper.example.org", "username": "u", "password": "p"}),
    ("_agouti_downloads", "agouti", "/api/agouti/download/{}/resume", {"url": "https://agouti.example.org", "api_key": "k"}),
    ("_archive_fetches", "archive", "/api/camtrapdp/fetch-archive/{}/resume", None),
    ("_clones", "git", "/api/software/clone/{}/resume", None),
])
def test_a_fetch_that_is_going_is_not_resumed(monkeypatch, statuses, source_type, route, body):
    from wildintel_publisher.web.main import app

    task_id = f"resumed{statuses}".replace("_", "-")
    build_sessions().write_fetch_phase(
        task_id, product_type="camtrapdp", source_type=source_type, status="running", error=None,
        fetch={"source_type": source_type, "params": {}, "output_dir": str(get_sessions_dir() / task_id), "input_dir": None},
    )
    going = {"status": "running", "path": None, "error": None}
    monkeypatch.setitem(getattr(sources, statuses), task_id, going)

    with TestClient(app) as client:
        refused = client.post(route.format(task_id), json=body)

    assert refused.status_code == 409, refused.text
    assert refused.json()["type"].endswith("#already-running")
    assert getattr(sources, statuses)[task_id] is going
