"""An AI model, from its folder to what each record repository would upload. Dry runs, so nothing leaves the computer."""
import time
import zipfile
from pathlib import Path

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient
from huggingface_hub.utils import RepositoryNotFoundError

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


def test_the_source_step_offers_the_checks_of_a_model_and_runs_them(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_model(tmp_path / "model", base_model={"name": "YOLOv8", "license": "MIT"})

    with TestClient(app) as client:
        offered = client.get("/api/product/source-checks", params={"product_type": "ai_model"})
        assert offered.status_code == 200, offered.text
        assert [(c["id"], c["default"]) for c in offered.json()] == [("base_model_license", "warn"), ("everything_published", "warn")]

        ran = client.post("/api/product/run-source-checks", json={
            "product_type": "ai_model", "input_dir": str(folder), "checks": ["everything_published", "base_model_license", "nope"],
        })
        assert ran.status_code == 200, ran.text
        answers = {r["check"]: r for r in ran.json()["results"]}
        assert list(answers) == ["everything_published", "base_model_license"]  # in the order asked, and without the one that is not one
        assert (answers["everything_published"]["ok"], answers["everything_published"]["failures"]) == (False, ["train.py"])
        assert answers["base_model_license"]["ok"] is False and "YOLOv8" in answers["base_model_license"]["failures"][0]

        # With the same license, and nothing else in the folder, both pass.
        (folder / "train.py").unlink()
        (folder / "model.yaml").write_text(yaml.safe_dump({**CARD, "base_model": {"name": "YOLOv8", "license": "AGPL-3.0"}}), encoding="utf-8")
        again = client.post("/api/product/run-source-checks", json={"product_type": "ai_model", "input_dir": str(folder), "checks": ["base_model_license", "everything_published"]})
        assert [r["ok"] for r in again.json()["results"]] == [True, True]

        # A folder without weights is refused, and so is an unknown type.
        (folder / "weights" / "toy.pt").unlink()
        refused = client.post("/api/product/run-source-checks", json={"product_type": "ai_model", "input_dir": str(folder), "checks": ["everything_published"]})
        assert refused.status_code == 400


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


def test_hugging_face_gets_the_model_and_hands_it_on(tmp_path, monkeypatch):
    from wildintel_publisher.web.main import app
    folder = _write_model(tmp_path / "model")
    product.generate_metadata_json(product.AI_MODEL, folder)
    seen = {}
    hfh_upload, record_upload = repositories.HfhSteps.upload, repositories.RecordSteps.upload

    async def to_hub(self, cfg, upload):
        await hfh_upload(self, cfg, upload)
        seen["hub_files"] = sorted(
            p.relative_to(upload.build_dir).as_posix() for p in upload.build_dir.rglob("*") if p.is_file()
        )
        seen["card"] = (upload.build_dir / "README.md").read_text(encoding="utf-8")

    async def to_record(self, cfg, upload):
        await record_upload(self, cfg, upload)
        with zipfile.ZipFile(upload.build_dir / "ai_model.zip") as zf:
            seen["zipped"] = sorted(zf.namelist())

    monkeypatch.setattr(repositories.HfhSteps, "upload", to_hub)
    monkeypatch.setattr(repositories.RecordSteps, "upload", to_record)
    with TestClient(app) as client:
        task = client.post("/api/publish/start", json={
            "input_dir": str(folder), "version": "1.0", "dry_run": True, "repos": [
                {"repo": "hfh", "repo_id": "me/model", "output_dir": str(tmp_path / "hfh")},
                {"repo": "zenodo", "environment": "sandbox", "output_dir": str(tmp_path / "zenodo")},
            ],
        }).json()["task_id"]
        for _ in range(500):
            status = client.get(f"/api/publish/{task}").json()
            if status["status"] != "running":
                break
            time.sleep(0.02)

    assert status["status"] == "done", status
    assert status["repos"]["hfh"]["repo_url"] == "https://huggingface.co/me/model"  # a model, not a dataset
    assert {"model.yaml", "weights/toy.pt", "additional_info/results.csv"} <= set(seen["hub_files"])
    assert "train.py" not in seen["hub_files"] and not [f for f in seen["hub_files"] if f.endswith(".zip")]
    assert seen["card"].startswith("---\nlicense: agpl-3.0\n")
    assert seen["zipped"] == ["additional_info/results.csv", "model.yaml", "weights/toy.pt"]


def test_a_model_is_uploaded_to_a_repository_of_models(tmp_path):
    from unittest.mock import MagicMock, patch

    from wildintel_publisher.entrypoints.wiring import hfh as wiring

    folder = _write_model(tmp_path / "model")
    product.generate_metadata_json(product.AI_MODEL, folder)
    hub = "wildintel_publisher.modules.repositories.hfh.infrastructure.hub"
    api = MagicMock()
    api.repo_info.side_effect = RepositoryNotFoundError("no", response=httpx.Response(404, request=httpx.Request("GET", "https://x")))
    api.list_repo_refs.return_value.tags = []
    service = wiring.build_hfh()
    export = tmp_path / "export"
    service.prepare(input_dir=folder, output_dir=export, metadata=MagicMock(message=None, repository_code=None))

    with patch(f"{hub}.whoami", return_value={"name": "me"}), patch(f"{hub}.HfApi", return_value=api), \
         patch(f"{hub}.create_repo") as create:
        url = service.upload(export, repo_id="me/model", token="hf_x")
        service.tag_release(repo_id="me/model", token="hf_x", version="1.0", product_type="ai_model")

    assert url == "https://huggingface.co/me/model"
    assert create.call_args.kwargs["repo_type"] == "model"
    assert api.upload_folder.call_args.kwargs["repo_type"] == "model"
    assert api.create_tag.call_args.kwargs["repo_type"] == "model"


def test_the_zenodo_record_links_the_training_data_and_the_code():
    metadata = build_zenodo_metadata(
        title="T", description="D", authors=[], license_id="AGPL-3.0", communities=None, related_identifier_url=None,
        product_type="ai_model", training_dataset="10.5281/zenodo.123", code_url="https://github.com/example/toy",
    )

    assert metadata["upload_type"] == "model"
    assert [(r["relation"], r["scheme"]) for r in metadata["related_identifiers"]] == [
        ("isDerivedFrom", "doi"), ("isSupplementedBy", "url"),
    ]


def _api():
    from wildintel_publisher.web.main import app
    return TestClient(app, base_url="http://127.0.0.1:8000")


def test_a_folder_with_only_weights_is_completed_in_the_editor_without_touching_it(tmp_path):
    folder = tmp_path / "bare"
    (folder / "weights").mkdir(parents=True)
    (folder / "weights" / "m.pt").write_bytes(b"1234")

    with _api() as client:
        found = client.post("/api/ai-model/resolve-source", json={"path": str(folder)}).json()
        assert found["status"] == "valid", found
        shown = client.get("/api/ai-model/card", params={"path": found["workingDir"]}).json()
        assert shown["weights"] == [{"name": "m.pt", "size": 4}] and shown["card"]["title"] is None
        saved = client.post("/api/ai-model/update-card", json={
            "input_dir": found["workingDir"],
            "card": {"title": "Mine", "version": "1.0", "authors": [{"name": "Ana"}], "metrics": {"F1": "0.5"}},
        })
        assert saved.status_code == 200, saved.json()
        again = client.get("/api/ai-model/card", params={"path": found["workingDir"]}).json()["card"]

    assert (again["title"], again["metrics"]) == ("Mine", {"F1": "0.5"})
    assert sorted(p.name for p in folder.rglob("*")) == ["m.pt", "weights"]


def test_a_model_in_a_zip_inside_a_folder_is_found(tmp_path):
    source = _write_model(tmp_path / "model")
    archive = tmp_path / "model.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for path in source.rglob("*"):
            zf.write(path, f"inner/{path.relative_to(source).as_posix()}")

    with _api() as client:
        found = client.post("/api/ai-model/resolve-source", json={"path": str(archive)}).json()
        shown = client.get("/api/ai-model/card", params={"path": found["workingDir"]}).json()

    assert shown["card"]["title"] == "Toy detector" and [w["name"] for w in shown["weights"]] == ["toy.pt"]


def test_what_is_wrong_with_a_source_is_told(tmp_path):
    (tmp_path / "empty").mkdir()

    with _api() as client:
        found = client.post("/api/ai-model/resolve-source", json={"path": str(tmp_path / "empty")}).json()
        refused = client.post("/api/ai-model/update-card", json={"input_dir": str(tmp_path), "card": {"code_url": "x"}})

    assert found["status"] == "invalid" and "weights" in found["error"]
    assert refused.status_code == 422


def _publish_dry(client, tmp_path, working_dir, session):
    task = client.post("/api/publish/start", json={
        "input_dir": working_dir, "version": "1.0", "dry_run": True, "session_task_id": session,
        "repos": [{"repo": "zenodo", "environment": "sandbox", "output_dir": str(tmp_path / "out")}],
    }).json()["task_id"]
    for _ in range(500):
        status = client.get(f"/api/publish/{task}").json()
        if status["status"] != "running":
            return status
        time.sleep(0.02)


def test_a_dry_run_leaves_the_working_copy_for_the_real_publication(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_model(tmp_path / "model")
    with TestClient(app) as client:
        resolved = client.post("/api/ai-model/resolve-source", json={"path": str(folder)}).json()
        working_dir = resolved["workingDir"]
        assert client.post("/api/camtrapdp/generate-metadata", json={"input_dir": working_dir, "product_type": "ai_model"}).status_code == 200

        first = _publish_dry(client, tmp_path, working_dir, resolved["taskId"])
        assert first["status"] == "done", first
        assert (Path(working_dir) / "weights" / "toy.pt").is_file()
        assert not (Path(working_dir).parent / "zenodo-lock").exists()

        second = _publish_dry(client, tmp_path, working_dir, resolved["taskId"])
        assert second["status"] == "done", second


def test_a_zip_address_with_a_password_is_refused_and_not_kept():
    from wildintel_publisher.web.main import app
    with TestClient(app) as client:
        answer = client.post("/api/ai-model/resolve-source", json={"path": "https://user:secret@example.org/model.zip"}).json()
        sessions = client.get("/api/publish/sessions").text

    assert answer["status"] == "invalid" and "user or password" in answer["error"]
    assert "secret" not in str(answer) and "secret" not in sessions
    assert "https://example.org/model.zip" in sessions


def test_classes_written_as_a_mapping_are_ordered_by_number(tmp_path):
    names = {str(n): f"c{n}" for n in range(12)}  # "10" and "11" sort before "2" as text
    card = product.generate_metadata_json(product.AI_MODEL, _write_model(tmp_path / "m", classes=names))
    from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import read_model_card
    assert read_model_card(tmp_path / "m").classes == [f"c{n}" for n in range(12)]
    assert card["title"]


@pytest.mark.parametrize("classes", [{0: "cat", "x": "dog"}, {0: "cat", 2: "dog"}, {1: "cat", 2: "dog"}, {0: "a", "0": "b"}])
def test_classes_that_cannot_be_numbered_are_refused_with_a_message(tmp_path, classes):
    with pytest.raises(InvalidProduct, match="class"):
        product.generate_metadata_json(product.AI_MODEL, _write_model(tmp_path / "m", classes=classes))


def test_mixed_class_keys_are_a_message_and_not_a_server_error(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_model(tmp_path / "model")
    (folder / "model.yaml").write_text("classes: {0: cat, '1': dog, x: bird}\n", encoding="utf-8")
    with TestClient(app) as client:
        answer = client.post("/api/ai-model/resolve-source", json={"path": str(folder)})

    assert answer.status_code == 200 and answer.json()["status"] == "invalid", answer.text
    assert "whole number" in answer.json()["error"]
