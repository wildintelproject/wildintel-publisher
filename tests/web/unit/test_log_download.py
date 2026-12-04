"""The log can be downloaded while the app goes on writing in it."""
from fastapi.testclient import TestClient


def test_the_log_downloaded_is_what_it_held_when_asked(tmp_path, monkeypatch):
    from wildintel_publisher.shared import logging_setup
    from wildintel_publisher.web.main import app

    log = tmp_path / "app.log"
    log.write_text("one line\n")
    monkeypatch.setattr(logging_setup, "log_file", lambda: log)
    name, content = logging_setup.log_snapshot()
    log.write_text("one line\nanother\n")

    assert (name, content) == ("app.log", b"one line\n")
    response = TestClient(app).get("/api/settings/log")
    assert response.content == b"one line\nanother\n"
    assert response.headers["content-disposition"] == 'attachment; filename="app.log"'
