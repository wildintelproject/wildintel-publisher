"""A YOLO dataset written as ``<split>/images`` and ``<split>/labels``, as Roboflow exports it (examples/ai_datasets/roboflow)."""
import shutil
import time
import zipfile
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

import wildintel_publisher.entrypoints.wiring.products  # noqa: F401  (registers the adapters)
from wildintel_publisher.modules.publishing.application import repositories

EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "ai_datasets" / "roboflow"


def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


def _tree(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def _resolve(client, source: Path) -> dict:
    response = client.post("/api/yolo/resolve-local-source", json={"path": str(source)})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_folder_is_arranged_as_images_split_in_the_working_copy_and_left_as_it_was(tmp_path):
    source = tmp_path / "dataset"
    shutil.copytree(EXAMPLES / "basic", source)
    before = _tree(source)
    with _client() as client:
        found = _resolve(client, source)
        assert found["status"] == "valid", found
        working = Path(found["workingDir"])
        assert client.post("/api/yolo/structure-check", json={"input_dir": str(working)}).json()["ok"]
        fields = client.get("/api/yolo/data-yaml-fields", params={"path": str(working)}).json()

    assert sorted(p.name for p in (working / "images").iterdir()) == ["test", "train", "val"]  # valid is val
    assert (working / "labels" / "val" / "img_fox_001.txt").is_file()
    assert not (working / "valid").exists() and not (working / "train").exists()
    config = yaml.safe_load((working / "data.yaml").read_text(encoding="utf-8"))
    assert (config["train"], config["val"], config["test"]) == ("images/train", "images/val", "images/test")
    assert config["names"] == ["deer", "fox", "bird"]
    assert fields["class_names"] == ["deer", "fox", "bird"]
    assert (working / "README.roboflow.txt").is_file()  # what else it holds goes on as an extra file
    assert _tree(source) == before  # the user's folder is as it was, data.yaml included


def test_the_files_are_linked_and_not_copied(tmp_path):
    source = tmp_path / "dataset"
    shutil.copytree(EXAMPLES / "basic", source)
    with _client() as client:
        working = Path(_resolve(client, source)["workingDir"])

    assert (working / "images" / "train" / "img_fox_001.jpg").samefile(source / "train" / "images" / "img_fox_001.jpg")


def test_the_zip_of_the_example_is_read_too(tmp_path):
    with _client() as client:
        found = _resolve(client, EXAMPLES / "zip" / "example-dataset.zip")
        assert found["status"] == "valid", found
        assert client.post("/api/yolo/structure-check", json={"input_dir": found["workingDir"]}).json()["ok"]


def test_reading_again_starts_from_the_dataset_as_it_is_now(tmp_path):
    source = tmp_path / "dataset"
    shutil.copytree(EXAMPLES / "basic", source)
    with _client() as client:
        first = _resolve(client, source)
        (source / "valid" / "images" / "img_fox_001.jpg").unlink()
        (source / "valid" / "labels" / "img_fox_001.txt").unlink()
        second = client.post("/api/yolo/resolve-local-source", json={"path": str(source), "session_task_id": first["taskId"]}).json()

    assert second["status"] == "valid", second
    assert not (Path(second["workingDir"]) / "images" / "val" / "img_fox_001.jpg").exists()


def test_a_split_in_two_folders_is_refused_with_a_message(tmp_path):
    source = tmp_path / "dataset"
    shutil.copytree(EXAMPLES / "basic", source)
    shutil.copytree(source / "valid", source / "val")
    with _client() as client:
        found = _resolve(client, source)

    assert found["status"] == "invalid" and "val/ and valid/" in found["error"]


def test_a_dataset_with_its_own_images_folder_is_not_rearranged(tmp_path):
    from wildintel_publisher.modules.products.infrastructure import yolo_adapter
    source = tmp_path / "dataset"
    shutil.copytree(EXAMPLES / "basic", source)
    assert yolo_adapter.split_first_layout(source) == {"train": "train", "val": "valid", "test": "test"}
    (source / "images").mkdir()  # an images/ folder of its own wins

    assert yolo_adapter.split_first_layout(source) == {}


def test_what_is_published_is_in_the_images_split_layout(tmp_path, monkeypatch):
    source = tmp_path / "dataset"
    shutil.copytree(EXAMPLES / "basic", source)
    zipped = {}
    original = repositories.RecordSteps.upload

    async def upload(self, cfg, upload):
        await original(self, cfg, upload)
        for archive in sorted(upload.build_dir.glob("*.zip")):
            with zipfile.ZipFile(archive) as zf:
                zipped[archive.name] = zf.namelist()

    monkeypatch.setattr(repositories.RecordSteps, "upload", upload)
    with _client() as client:
        found = _resolve(client, source)
        edited = {  # what the metadata step of the wizard asks for, which a Roboflow data.yaml does not say
            "input_dir": found["workingDir"], "session_task_id": found["taskId"], "title": "Example", "description": "Made up.",
            "version": "1.0", "license": {"id": "CC-BY-4.0"}, "authors": [{"name": "Jane Doe"}],
        }
        assert client.post("/api/yolo/update-data-yaml", json=edited).status_code == 200
        assert client.post("/api/camtrapdp/generate-metadata", json={"input_dir": found["workingDir"], "product_type": "yolo"}).status_code == 200
        task = client.post("/api/publish/start", json={
            "input_dir": found["workingDir"], "version": "1.0", "dry_run": True, "session_task_id": found["taskId"],
            "repos": [{"repo": "zenodo", "environment": "sandbox", "output_dir": str(tmp_path / "out")}],
        }).json()["task_id"]
        for _ in range(1000):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)

    assert status["status"] == "done", status
    names = [name for names in zipped.values() for name in names]
    assert "images/val/img_deer_001.jpg" in names and "labels/val/img_deer_001.txt" in names
    assert not any(name.startswith(("valid/", "train/", "test/")) for name in names)
