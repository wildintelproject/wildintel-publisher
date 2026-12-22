"""What a destination uploads must not depend on which one went before it. Dry runs, so nothing leaves the computer."""
import time
import zipfile
from pathlib import Path

import subprocess

import pytest
from fastapi.testclient import TestClient

from tests.conftest import _write_camtrapdp
from tests.integration.test_yolo_hfh_pipeline_cli import _write_yolo_dataset
from tests.unit.test_software_adapter import _init_real_git_repo
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.publishing.application import repositories

CITATION = {
    "cff-version": "1.2.0", "title": "my-app", "version": "2.1.0", "license": "MIT", "abstract": "An app.",
    "authors": [{"given-names": "Jane", "family-names": "Doe"}],
}


@pytest.fixture
def zipped(monkeypatch):
    """The names inside the zip each record repository built, by repository."""
    seen: dict[str, list[str]] = {}
    original = repositories.RecordSteps.upload

    async def upload(self, cfg, upload):
        await original(self, cfg, upload)
        for archive in upload.build_dir.glob("*.zip"):
            with zipfile.ZipFile(archive) as zf:
                seen[cfg["repo"]] = sorted(n for n in zf.namelist() if not n.endswith("/"))

    monkeypatch.setattr(repositories.RecordSteps, "upload", upload)
    return seen


def _dry_run(tmp_path: Path, input_dir: Path, version: str, *repos: str) -> None:
    from wildintel_publisher.web.main import app
    configs = [
        {
            "repo": r.removesuffix(":link"), "mirror_images": not r.endswith(":link"), "environment": "sandbox",
            "repo_id": "me/data", "community_id": "c", "output_dir": str(tmp_path / "out" / r.removesuffix(":link")),
            "fit_archive_size": False,
        }
        for r in repos
    ]
    with TestClient(app) as client:
        task = client.post("/api/publish/start", json={
            "input_dir": str(input_dir), "version": version, "repos": configs, "dry_run": True,
        }).json()["task_id"]
        for _ in range(500):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)
    assert status["status"] == "done", status


def _software(root: Path) -> Path:
    folder = _init_real_git_repo(root, citation_cff=CITATION)
    subprocess.run(["git", "add", "-A"], cwd=folder, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "release"], cwd=folder, check=True)
    subprocess.run(["git", "tag", "2.1.0"], cwd=folder, check=True)
    product.generate_metadata_json(product.SOFTWARE, folder)
    return folder


@pytest.mark.parametrize(("first", "second"), [("zenodo", "b2share"), ("b2share", "zenodo")])
def test_the_code_reaches_the_second_repository_too(tmp_path, zipped, first, second):
    _dry_run(tmp_path, _software(tmp_path / "app"), "2.1.0", first, second)

    assert zipped[second] == zipped[first] == ["CITATION.cff", "main.py"]


def test_the_local_images_reach_a_repository_behind_one_that_only_links(tmp_path, zipped, monkeypatch):
    # The official validator goes to the network for its schema.
    monkeypatch.setattr(
        "wildintel_publisher.modules.products.infrastructure.common.validate_camtrap_dp", lambda *a, **k: None,
    )
    folder = _write_camtrapdp(tmp_path / "package", include_private_media=False)
    (folder / "pics").mkdir()
    (folder / "pics" / "m1.jpg").write_bytes(b"fake-jpeg")
    (folder / "media.csv").write_text(
        "mediaID,deploymentID,filePath,fileName,filePublic\nm1,d1,pics/m1.jpg,m1.jpg,true\n", encoding="utf-8",
    )
    product.generate_metadata_json(product.CAMTRAPDP, folder)

    _dry_run(tmp_path, folder, "1.0", "hfh:link", "zenodo")

    assert any(name.endswith("/m1.jpg") for name in zipped["zenodo"]), zipped["zenodo"]


def test_a_missing_image_stops_the_publication_before_anything_is_released(tmp_path, monkeypatch):
    from wildintel_publisher.web.main import app
    monkeypatch.setattr(
        "wildintel_publisher.modules.products.infrastructure.common.validate_camtrap_dp", lambda *a, **k: None,
    )
    folder = _write_camtrapdp(tmp_path / "package", include_private_media=False)
    (folder / "media.csv").write_text(
        "mediaID,deploymentID,filePath,fileName,filePublic\nm1,d1,pics/gone.jpg,gone.jpg,true\n", encoding="utf-8",
    )
    product.generate_metadata_json(product.CAMTRAPDP, folder)
    released = []

    async def release(self, cfg, **kwargs):
        released.append(cfg["repo"])

    monkeypatch.setattr(repositories.RecordSteps, "release", release)
    monkeypatch.setattr(repositories.HfhSteps, "release", release)
    with TestClient(app) as client:
        task = client.post("/api/publish/start", json={
            "input_dir": str(folder), "version": "1.0", "dry_run": True, "repos": [
                {"repo": "hfh", "mirror_images": False, "repo_id": "me/data", "output_dir": str(tmp_path / "hfh")},
                {"repo": "zenodo", "environment": "sandbox", "output_dir": str(tmp_path / "zenodo")},
            ],
        }).json()["task_id"]
        for _ in range(500):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)

    assert status["status"] == "error", status
    assert "gone.jpg" in status["error"] and "nothing was published" in status["error"]
    assert released == []


@pytest.mark.parametrize("output_mode", ["prepared", "passthrough"])
def test_what_only_hugging_face_needs_does_not_reach_the_next_repository(tmp_path, zipped, output_mode):
    from wildintel_publisher.web.main import app
    folder = _write_yolo_dataset(tmp_path / "yolo")
    (folder / "images" / "val" / "metadata.jsonl").write_text('{"file_name": "img0.jpg", "mine": 1}\n', encoding="utf-8")
    product.generate_metadata_json(product.YOLO, folder)
    with TestClient(app) as client:
        task = client.post("/api/publish/start", json={
            "input_dir": str(folder), "version": "1.0", "dry_run": True, "repos": [
                {"repo": "hfh", "repo_id": "me/data", "output_mode": output_mode, "output_dir": str(tmp_path / "hfh")},
                {"repo": "zenodo", "environment": "sandbox", "fit_archive_size": False,
                 "output_dir": str(tmp_path / "zenodo")},
            ],
        }).json()["task_id"]
        for _ in range(500):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)

    assert status["status"] == "done", status
    names = zipped["zenodo"]
    assert "images/train/img0.jpg" in names and "labels/train/img0.txt" in names
    # The dataset's own metadata.jsonl is kept under its name; the generated ones and the record are not there.
    assert [n for n in names if n.endswith(".jsonl")] == ["images/val/metadata.jsonl"], names
    assert not [n for n in names if "record" in n or "hfh" in n], names
