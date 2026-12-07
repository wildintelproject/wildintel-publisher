"""/api/publications over a whole run of the web app: a folder is taken as source, edited, published and recorded."""
import json
import time
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from tests.conftest import _write_camtrapdp


def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


@pytest.fixture(autouse=True)
def _no_records(monkeypatch, tmp_path):
    from wildintel_publisher.entrypoints.wiring import publications
    monkeypatch.setattr(publications, "publications_dir", lambda: tmp_path / "publications")


@pytest.fixture(autouse=True)
def _valid_package(monkeypatch):
    monkeypatch.setattr(
        "wildintel_publisher.modules.products.infrastructure.common.validate_camtrap_dp",
        lambda output_dir, *, patch_missing_profile=True: None,
    )


def _publish(client: TestClient, source, record_id: str | None, title: str, version: str, zenodo_id: int) -> dict:
    resolved = client.post("/api/camtrapdp/resolve-local-source", json={"path": str(source)}).json()
    assert resolved["status"] == "valid", resolved
    input_dir, session = resolved["workingDir"], resolved["taskId"]
    response = client.post("/api/camtrapdp/update-datapackage", json={
        "input_dir": input_dir, "session_task_id": session, "title": title, "version": version,
    })
    assert response.status_code == 200, response.text
    response = client.post("/api/camtrapdp/generate-metadata", json={
        "input_dir": input_dir, "product_type": "camtrapdp", "session_task_id": session, "record_id": record_id,
    })
    assert response.status_code == 200, response.text

    def fake_prepare(*, input_dir, output_dir, **kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "metadata.json").write_text((input_dir / "metadata.json").read_text(encoding="utf-8"), encoding="utf-8")

    def fake_upload(output_dir, **kwargs):
        (output_dir / "zenodo_record.json").write_text(json.dumps({"doi": None}), encoding="utf-8")

    release = {"doi": f"10.5281/zenodo.{zenodo_id}", "record_url": f"https://zenodo.org/records/{zenodo_id}"}
    zenodo = "wildintel_publisher.modules.repositories.zenodo.application.use_cases.ZenodoUseCases"
    with (
        patch(f"{zenodo}.prepare", side_effect=fake_prepare),
        patch(f"{zenodo}.upload", side_effect=fake_upload),
        patch(f"{zenodo}.release", return_value=release),
        patch(f"{zenodo}.copy_prepared_output"),
    ):
        task = client.post("/api/publish/start", json={
            "input_dir": input_dir, "session_task_id": session, "version": version,
            "repos": [{"repo": "zenodo", "token": "t", "environment": "production", "output_dir": str(source.parent / "out")}],
        }).json()["task_id"]
        for _ in range(250):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running" and ("record_id" in status or "record_error" in status):
                return status
            time.sleep(0.02)
    raise AssertionError(status)


def test_a_publication_is_recorded_and_the_next_version_starts_from_it(tmp_path):
    source = _write_camtrapdp(tmp_path / "source")
    with _client() as client:
        first = _publish(client, source, None, "Lynx in Doñana", "1.0", 1)
        assert first["status"] == "done", first

        [record] = client.get("/api/publications").json()
        assert record["id"] == first["record_id"]
        assert record["source"] == {"kind": "local", "params": {"path": str(source)}}
        assert record["changes"]["datapackage"]["title"] == {"value": "Lynx in Doñana", "source": "Test Dataset"}
        assert record["versions"][0]["counts"] == {"deployments": 1, "media": 2, "observations": 2}

        applied = client.post(f"/api/publications/{record['id']}/changes", json={
            "section": "datapackage", "fields": {"title": "Test Dataset"},
        }).json()
        assert applied == {"values": {"title": "Lynx in Doñana"}, "conflicts": []}

        comparison = client.post(f"/api/publications/{record['id']}/compare", json={"input_dir": str(source)}).json()
        assert comparison["current"] == comparison["previous"]

        second = _publish(client, source, record["id"], "Lynx in Doñana", "2.0", 2)
        assert second["record_id"] == record["id"]
        [updated] = client.get("/api/publications").json()
        assert [v["version"] for v in updated["versions"]] == ["1.0", "2.0"]

        assert client.delete(f"/api/publications/{record['id']}").json() == {"ok": True}
        assert client.get("/api/publications").json() == []


def test_something_published_before_is_added_from_what_the_lookup_finds():
    from wildintel_publisher.modules.publishing.domain.previous import FoundRecord, PreviousVersion

    found = PreviousVersion(title="Old", version="2.0", zenodo=FoundRecord(record_id="7", environment="production", url="u", doi="d"))
    with patch(
        "wildintel_publisher.modules.publishing.application.publish.PublishingUseCases.find_previous_version",
        return_value=found,
    ), _client() as client:
        body = {"product_type": "camtrapdp", "repo": "zenodo", "identifier": "7"}
        added = client.post("/api/publications/add", json=body)
        assert added.status_code == 200, added.text
        assert added.json()["versions"][0]["targets"][0]["id"] == "7"
        assert client.post("/api/publications/add", json=body).status_code == 400


def test_an_unknown_record_is_not_found():
    with _client() as client:
        response = client.post(f"/api/publications/{'0' * 32}/compare", json={"input_dir": "."})
    assert response.status_code == 404
