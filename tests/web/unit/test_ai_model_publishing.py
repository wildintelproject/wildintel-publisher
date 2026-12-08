"""An AI model, from its folder to what each record repository would upload. Dry runs, so nothing leaves the computer."""
import time
import zipfile
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import wildintel_publisher.entrypoints.wiring.products  # noqa: F401  (registers the adapters)
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.publishing.application import repositories
from wildintel_publisher.modules.repositories.zenodo.domain.deposit import build_zenodo_metadata
from wildintel_publisher.shared.errors import InvalidProduct

CARD = {
    "title": "Toy detector", "description": "Finds shapes.", "version": 1.0, "license": "AGPL-3.0",
    "authors": [{"name": "Jane Doe", "affiliation": "Test Org"}], "task": "object detection", "architecture": "YOLOv8n",
    "classes": {1: "square", 0: "circle"}, "metrics": {"Macro F1": 0.9}, "training_dataset": "10.5281/zenodo.123",
    "code_url": "https://github.com/example/toy",
}


def _write_model(root: Path, **changes) -> Path:
    (root / "weights").mkdir(parents=True)
    (root / "weights" / "toy.pt").write_bytes(b"not-really-weights")
    (root / "additional_info").mkdir()
    (root / "additional_info" / "results.csv").write_text("epoch,loss\n1,0.5\n", encoding="utf-8")
    (root / "train.py").write_text("print('code')\n", encoding="utf-8")
    (root / "model.yaml").write_text(yaml.safe_dump({**CARD, **changes}), encoding="utf-8")
    return root


def test_the_metadata_is_read_from_model_yaml(tmp_path):
    metadata = product.generate_metadata_json(product.AI_MODEL, _write_model(tmp_path / "model"))

    assert (metadata["title"], metadata["version"]) == ("Toy detector", "1.0")
    assert metadata["license"]["id"] == "AGPL-3.0"
    assert (metadata["training_dataset"], metadata["code_url"]) == ("10.5281/zenodo.123", "https://github.com/example/toy")
    assert product.missing_required_fields(metadata) == []


@pytest.mark.parametrize("changes", [{"clases": ["x"]}, {"code_url": "github.com/x"}, {"training_dataset": "XXXXX"}])
def test_a_wrong_model_yaml_is_refused(tmp_path, changes):
    with pytest.raises(InvalidProduct):
        product.generate_metadata_json(product.AI_MODEL, _write_model(tmp_path / "model", **changes))


def test_a_model_without_weights_is_refused(tmp_path):
    folder = _write_model(tmp_path / "model")
    (folder / "weights" / "toy.pt").unlink()

    with pytest.raises(InvalidProduct, match="weights"):
        product.generate_metadata_json(product.AI_MODEL, folder)


@pytest.mark.parametrize(("first", "second"), [("zenodo", "b2share"), ("b2share", "zenodo")])
def test_both_records_hold_the_model_and_no_code(tmp_path, monkeypatch, first, second):
    from wildintel_publisher.web.main import app
    folder = _write_model(tmp_path / "model")
    product.generate_metadata_json(product.AI_MODEL, folder)
    zipped, readmes = {}, {}
    original = repositories.RecordSteps.upload

    async def upload(self, cfg, upload):
        await original(self, cfg, upload)
        with zipfile.ZipFile(upload.build_dir / "ai_model.zip") as zf:
            zipped[cfg["repo"]] = sorted(zf.namelist())
        readmes[cfg["repo"]] = (upload.build_dir / "README.md").read_text(encoding="utf-8")

    monkeypatch.setattr(repositories.RecordSteps, "upload", upload)
    with TestClient(app) as client:
        task = client.post("/api/publish/start", json={
            "input_dir": str(folder), "version": "1.0", "dry_run": True, "repos": [
                {"repo": r, "environment": "sandbox", "community_id": "c", "output_dir": str(tmp_path / "out" / r)}
                for r in (first, second)
            ],
        }).json()["task_id"]
        for _ in range(500):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)

    assert status["status"] == "done", status
    assert zipped[first] == zipped[second] == ["additional_info/results.csv", "model.yaml", "weights/toy.pt"]
    for text in readmes.values():
        assert "| Architecture | YOLOv8n |" in text and "- `0` circle" in text and "| Macro F1 | 0.9 |" in text
        assert "10.5281/zenodo.123" in text and "https://github.com/example/toy" in text


def test_hugging_face_does_not_take_models_yet(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_model(tmp_path / "model")
    product.generate_metadata_json(product.AI_MODEL, folder)

    with TestClient(app) as client:
        task = client.post("/api/publish/start", json={
            "input_dir": str(folder), "version": "1.0", "dry_run": True,
            "repos": [{"repo": "hfh", "repo_id": "me/model", "output_dir": str(tmp_path / "hfh")}],
        }).json()["task_id"]
        for _ in range(500):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)

    assert status["status"] == "error" and "does not accept 'ai_model'" in status["error"], status


def test_the_zenodo_record_links_the_training_data_and_the_code():
    metadata = build_zenodo_metadata(
        title="T", description="D", authors=[], license_id="AGPL-3.0", communities=None, related_identifier_url=None,
        product_type="ai_model", training_dataset="10.5281/zenodo.123", code_url="https://github.com/example/toy",
    )

    assert metadata["upload_type"] == "other"
    assert [(r["relation"], r["scheme"]) for r in metadata["related_identifiers"]] == [
        ("isDerivedFrom", "doi"), ("isSupplementedBy", "url"),
    ]
