"""A YOLO dataset that comes in a zip, from this computer or from an address served for real on this machine."""
import functools
import http.server
import threading
import zipfile
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.web.unit.test_flows import _client, _flow, _no_records, _publish_with_the_assistant, _repositories, _wait  # noqa: F401
from tests.web.unit.test_yolo import _write_yolo_dataset


def _zip(folder: Path, target: Path, *, inside: str = "") -> Path:
    with zipfile.ZipFile(target, "w") as zf:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                zf.write(path, str(Path(inside) / path.relative_to(folder)))
    return target


@contextmanager
def _serving(folder: Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def _resolve(client, source: str, **extra) -> dict:
    response = client.post("/api/yolo/resolve-local-source", json={"path": source, **extra})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("inside", ["", "birds"])
def test_a_zip_is_extracted_and_left_as_it_was(tmp_path, inside):
    archive = _zip(_write_yolo_dataset(tmp_path / "dataset"), tmp_path / "birds.zip", inside=inside)
    before = archive.read_bytes()
    client = _client()

    found = _resolve(client, str(archive))

    assert found["status"] == "valid", found
    dataset = Path(found["datasetDir"])
    assert (dataset / "images" / "train" / "img0.jpg").is_file()
    assert client.post("/api/yolo/structure-check", json={"input_dir": found["datasetDir"]}).json()["ok"]
    assert archive.read_bytes() == before
    from wildintel_publisher.entrypoints import wiring
    manifest = wiring.build_sessions().read_manifest(found["taskId"])
    assert manifest["source_type"] == "zip" and manifest["fetch"]["params"] == {"path": str(archive)}


def test_reading_again_in_the_same_session_replaces_what_was_extracted(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    archive = _zip(source, tmp_path / "birds.zip")
    client = _client()
    first = _resolve(client, str(archive))
    (source / "images" / "train" / "img0.jpg").rename(source / "images" / "train" / "other.jpg")
    _zip(source, archive)

    again = _resolve(client, str(archive), session_task_id=first["taskId"])

    assert sorted(p.name for p in (Path(again["datasetDir"]) / "images" / "train").iterdir()) == ["other.jpg"]


def test_a_zip_at_an_address_is_downloaded(tmp_path):
    _zip(_write_yolo_dataset(tmp_path / "dataset"), tmp_path / "birds.zip")
    with _serving(tmp_path) as address:
        found = _resolve(_client(), f"{address}/birds.zip")

    assert found["status"] == "valid", found
    assert not list(Path(found["datasetDir"]).parent.glob("*.zip")), "the downloaded zip is not kept"


@pytest.mark.parametrize(("source", "says"), [
    ("{tmp}/missing.zip", "does not exist"),
    ("{tmp}/fake.zip", "not a zip"),
    ("{tmp}/empty.zip", "no data.yaml"),
    ("{url}/missing.zip", "HTTP 404"),
    ("{url}/fake.zip", "must download the zip itself"),
    ("http://me:secret@127.0.0.1/birds.zip", "no user or password"),
])
def test_what_is_not_a_zip_of_a_dataset_is_told(tmp_path, source, says):
    (tmp_path / "fake.zip").write_text("<html>")
    with zipfile.ZipFile(tmp_path / "empty.zip", "w") as zf:
        zf.writestr("readme.txt", "nothing here")
    with _serving(tmp_path) as address:
        found = _resolve(_client(), source.format(tmp=tmp_path, url=address))

    assert found["status"] == "invalid" and says in found["error"], found


def test_a_dataset_published_from_an_address_is_published_again_by_its_flow(tmp_path):
    source = _write_yolo_dataset(tmp_path / "dataset")
    _zip(source, tmp_path / "birds.zip")
    with _serving(tmp_path) as address, _client() as client, _repositories():
        record_id = _publish_with_the_assistant(client, f"{address}/birds.zip")
        [record] = client.get("/api/publications").json()
        assert record["source"] == {"kind": "archive", "params": {"url": f"{address}/birds.zip"}}

        flow = _flow(client, record_id)
        assert flow["ready"], flow["steps"]
        assert flow["path"] == f"{address}/birds.zip"
        task = client.post(f"/api/flows/{flow['flow_id']}/confirm", json={}).json()["task_id"]
        assert _wait(client, task)["status"] == "done"


def test_the_browser_lists_zips_only_when_asked(tmp_path):
    (tmp_path / "a.zip").write_bytes(b"x")
    (tmp_path / "notes.txt").write_text("x")
    client = _client()

    assert "files" not in client.get("/api/fs/browse", params={"path": str(tmp_path)}).json()
    found = client.get("/api/fs/browse", params={"path": str(tmp_path), "zips": "true"}).json()
    assert [f["name"] for f in found["files"]] == ["a.zip"]
