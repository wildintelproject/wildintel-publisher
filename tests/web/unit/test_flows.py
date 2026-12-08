"""/api/flows over a whole run of the web app: a YOLO dataset is published, and then published again by its flow."""
import json
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from fastapi.testclient import TestClient

from tests.web.unit.test_yolo import _write_yolo_dataset
from wildintel_publisher.modules.publishing.domain.previous import FoundRecord, PreviousVersion
from wildintel_publisher.shared.errors import MissingCredentials

ZENODO = "wildintel_publisher.modules.repositories.zenodo.application.use_cases.ZenodoUseCases"
PUBLISHING = "wildintel_publisher.modules.publishing.application.publish.PublishingUseCases"


def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


@pytest.fixture(autouse=True)
def _no_records(monkeypatch, tmp_path):
    from wildintel_publisher.entrypoints.wiring import publications
    monkeypatch.setattr(publications, "publications_dir", lambda: tmp_path / "publications")


@contextmanager
def _repositories(zenodo_id: int = 1, saved_token: bool = True):
    """Zenodo, and the lookup of what was published, without the network."""
    def fake_prepare(*, input_dir, output_dir, **kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "metadata.json").write_text((input_dir / "metadata.json").read_text(encoding="utf-8"), encoding="utf-8")

    def fake_upload(output_dir, **kwargs):
        (output_dir / "zenodo_record.json").write_text(json.dumps({"doi": None}), encoding="utf-8")

    def token(self, given, environment=None):
        if given or saved_token:
            return given or "saved"
        raise MissingCredentials("No Zenodo token.")

    found = PreviousVersion(
        title="Original title", version="1.0",
        zenodo=FoundRecord(record_id="1", environment="sandbox", url="https://sandbox.zenodo.org/records/1", version="1.0"),
    )
    release = {"doi": f"10.5281/zenodo.{zenodo_id}", "record_url": f"https://sandbox.zenodo.org/records/{zenodo_id}"}
    with (
        patch(f"{ZENODO}.prepare", side_effect=fake_prepare),
        patch(f"{ZENODO}.upload", side_effect=fake_upload) as upload,
        patch(f"{ZENODO}.release", return_value=release),
        patch(f"{ZENODO}.copy_prepared_output"),
        patch(f"{ZENODO}.resolve_token", token),
        patch(f"{ZENODO}.save_config"),
        patch(f"{PUBLISHING}.find_previous_version", return_value=found),
    ):
        yield upload


def _wait(client: TestClient, task_id: str) -> dict:
    for _ in range(250):
        status = client.get(f"/api/publish/{task_id}").json()
        if status["status"] != "running" and (status["dry_run"] or "record_id" in status or "record_error" in status):
            return status
        time.sleep(0.02)
    raise AssertionError(status)


def _publish_with_the_assistant(client: TestClient, source: Path) -> str:
    resolved = client.post("/api/yolo/resolve-local-source", json={"path": str(source)}).json()
    folder, session = resolved["workingDir"], resolved["taskId"]
    client.post("/api/yolo/deep-checks", json={
        "input_dir": folder, "checks": ["class_ids"], "session_task_id": session,
        "strictness": {"class_ids": "must", "image_labels": "skip", "orphan_labels": "skip", "class_use": "skip"},
    })
    response = client.post("/api/yolo/update-data-yaml", json={
        "input_dir": folder, "session_task_id": session, "title": "My title", "description": "Cats and dogs.",
        "version": "1.0", "license": {"id": "MIT", "name": "MIT License", "url": ""}, "authors": [{"name": "Jane Doe"}],
    })
    assert response.status_code == 200, response.text
    response = client.post("/api/camtrapdp/generate-metadata", json={
        "input_dir": folder, "product_type": "yolo", "session_task_id": session,
    })
    assert response.status_code == 200, response.text
    task = client.post("/api/publish/start", json={
        "input_dir": folder, "session_task_id": session, "version": "1.0",
        "repos": [{"repo": "zenodo", "token": "secret-token", "environment": "sandbox", "communities": "wildintel"}],
    }).json()["task_id"]
    return _wait(client, task)["record_id"]


def _flow(client: TestClient, record_id: str, **decided) -> dict:
    response = client.post("/api/flows", json={"record_id": record_id, **decided})
    assert response.status_code == 200, response.text
    return client.get(f"/api/flows/{response.json()['flow_id']}").json()


def _statuses(flow: dict) -> dict:
    return {name: step["status"] for name, step in flow["steps"].items()}


def test_a_flow_prepares_what_was_published_before_and_publishes_it_once_confirmed(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    with _client() as client, _repositories() as upload:
        record_id = _publish_with_the_assistant(client, source)
        [record] = client.get("/api/publications").json()
        assert record["recipe"]["repos"][0]["communities"] == "wildintel"
        assert record["recipe"]["checks"]["image_labels"] == "skip"
        assert "secret-token" not in json.dumps(record)
        uploads = upload.call_count

        flow = _flow(client, record_id)
        assert set(_statuses(flow).values()) <= {"ok", "warning"}, flow["steps"]
        assert flow["ready"] and not flow["running"]
        assert (flow["previous_version"], flow["version"]) == ("1.0", "2.0")
        assert flow["targets"] == [{"repo": "zenodo", "environment": "sandbox"}]
        assert flow["comparison"]["previous"] == flow["comparison"]["current"] == {"train images": 1, "val images": 1}
        assert upload.call_count == uploads, "nothing is published before confirming"

        task = client.post(f"/api/flows/{flow['flow_id']}/confirm", json={}).json()["task_id"]
        done = _wait(client, task)
        assert done["status"] == "done" and done["record_id"] == record_id, done

        [record] = client.get("/api/publications").json()
        assert [v["version"] for v in record["versions"]] == ["1.0", "2.0"]
        assert record["changes"]["data_yaml"]["title"]["value"] == "My title"
        assert yaml.safe_load((source / "data.yaml").read_text())["title"] == "Original title"


def test_a_flow_waits_when_the_source_changed_what_the_user_had_edited(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    with _client() as client, _repositories():
        record_id = _publish_with_the_assistant(client, source)
        _write_yolo_dataset(source, title="Changed in the source")

        flow = _flow(client, record_id)
        assert flow["steps"]["metadata"]["status"] == "waiting" and not flow["ready"]
        assert [c["field"] for c in flow["steps"]["metadata"]["conflicts"]] == ["title"]
        assert flow["steps"]["destinations"]["status"] == "pending"
        assert client.post(f"/api/flows/{flow['flow_id']}/confirm", json={}).status_code == 400

        again = _flow(client, record_id, flow_id=flow["flow_id"], resolved={"title": "source"})
        assert again["ready"], again["steps"]
        assert again["flow_id"] == flow["flow_id"]

        task = client.post(f"/api/flows/{flow['flow_id']}/confirm", json={}).json()["task_id"]
        assert _wait(client, task)["status"] == "done"
        [record] = client.get("/api/publications").json()
        assert record["title"] == "Changed in the source"
        assert "title" not in record["changes"].get("data_yaml", {})


def test_a_flow_stops_where_it_needs_the_user(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    with _client() as client, _repositories():
        record_id = _publish_with_the_assistant(client, source)

        gone = _flow(client, record_id, path=str(tmp_path / "nowhere"))
        assert gone["steps"]["source"]["status"] == "failed"
        assert gone["steps"]["checks"]["status"] == "pending"

        old = _flow(client, record_id, version="1.0")
        assert old["steps"]["metadata"]["status"] == "waiting"
        assert "newer than 1.0" in old["steps"]["metadata"]["message"]

        (source / "labels" / "train").mkdir(parents=True)
        (source / "labels" / "train" / "img0.txt").write_text("7 0.5 0.5 0.1 0.1\n")
        wrong = _flow(client, record_id)
        assert wrong["steps"]["source"]["status"] == "failed"
        assert "invalid label" in wrong["steps"]["source"]["message"]


def test_a_missing_token_is_asked_on_confirming_and_a_dry_run_records_nothing(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    with _client() as client:
        with _repositories():
            record_id = _publish_with_the_assistant(client, source)
        with _repositories(saved_token=False):
            flow = _flow(client, record_id)
            assert flow["ready"] and flow["needs_token"] == ["zenodo"]
            assert client.post(f"/api/flows/{flow['flow_id']}/confirm", json={}).status_code == 400

            response = client.post(f"/api/flows/{flow['flow_id']}/confirm", json={"dry_run": True})
            assert response.status_code == 200, response.text
            assert _wait(client, response.json()["task_id"])["status"] == "done"
        assert len(client.get("/api/publications").json()[0]["versions"]) == 1


def test_a_flow_can_be_forgotten_and_a_record_without_a_recipe_cannot_start_one(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    with _client() as client, _repositories():
        record_id = _publish_with_the_assistant(client, source)
        flow = _flow(client, record_id)
        assert client.delete(f"/api/flows/{flow['flow_id']}").json() == {"ok": True}
        assert client.get(f"/api/flows/{flow['flow_id']}").status_code == 404

        path = tmp_path / "publications" / f"{record_id}.json"
        record = json.loads(path.read_text())
        del record["recipe"]
        path.write_text(json.dumps(record))
        response = client.post("/api/flows", json={"record_id": record_id})
        assert response.status_code == 400 and "assistant" in response.json()["detail"]
        assert client.post("/api/flows", json={"record_id": "0" * 32}).status_code == 404
