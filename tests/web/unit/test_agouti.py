"""The Agouti routes of the web API."""
from fastapi.testclient import TestClient


def test_a_project_id_that_is_a_path_is_refused_and_the_key_is_never_answered():
    # Imported here: the web app sets up the log, which changes what the command line tests read.
    from wildintel_publisher.web.main import app

    client = TestClient(app)

    assert client.post("/api/agouti/download", json={"project_id": "../x", "api_key": "k"}).status_code == 422
    assert set(client.get("/api/agouti/config").json()) == {"base_url", "has_api_key"}
