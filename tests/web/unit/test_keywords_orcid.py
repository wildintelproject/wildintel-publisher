"""The keywords and the ORCID of the authors: from data.yaml and model.yaml to what each repository gets."""
import shutil
import time
import zipfile
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import wildintel_publisher.entrypoints.wiring.products  # noqa: F401  (registers the adapters)
from wildintel_publisher.modules.publishing.application import repositories
from wildintel_publisher.modules.repositories.b2share.domain.record import build_b2share_metadata
from wildintel_publisher.modules.repositories.zenodo.domain.deposit import build_zenodo_metadata
from wildintel_publisher.shared.keywords import normalize_keywords
from wildintel_publisher.shared.orcid import normalize_orcid

ULTRALYTICS = Path(__file__).resolve().parents[3] / "examples" / "ai_datasets" / "ultralytics" / "basic"
ID = "0000-0002-1825-0097"


def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


def _edited(working: str, task: str, **changes) -> dict:
    return {
        "input_dir": working, "session_task_id": task, "title": "Example", "description": "Made up.", "version": "1.0",
        "license": {"id": "CC-BY-4.0"}, "authors": [{"name": "Jane Doe", "affiliation": "Uni", "orcid": f"https://orcid.org/{ID}"}],
        "keywords": ["camera-trap", "deer", "Deer"], **changes,
    }


@pytest.mark.parametrize("written", [ID, ID.replace("-", ""), f"https://orcid.org/{ID}", f" orcid.org/{ID} "])
def test_an_orcid_is_kept_as_its_id(written):
    assert normalize_orcid(written) == ID


@pytest.mark.parametrize("written", ["0000-0002-1825-0096", "1234", "https://example.org/0000-0002-1825-0097", "0000-0002-1825-009Y"])
def test_what_is_not_an_orcid_is_refused(written):
    with pytest.raises(ValueError):
        normalize_orcid(written)


def test_keywords_are_trimmed_and_not_repeated():
    assert normalize_keywords(" a, b ,A,, c") == ["a", "b", "c"]


def test_zenodo_and_b2share_get_the_orcid_and_the_keywords():
    authors = [{"name": "Jane Doe", "affiliation": "Uni", "orcid": ID}, {"name": "John Roe"}]
    zenodo = build_zenodo_metadata(
        title="T", description="D", authors=authors, license_id="CC-BY-4.0", communities=None, related_identifier_url=None,
        keywords=["deer", "fox"],
    )
    assert zenodo["creators"] == [{"name": "Jane Doe", "affiliation": "Uni", "orcid": ID}, {"name": "John Roe"}]
    assert zenodo["keywords"] == ["deer", "fox"]
    b2share = build_b2share_metadata(
        title="T", description="D", authors=authors, license_id="CC-BY-4.0", related_identifier_url=None, keywords=["deer", "fox"],
    )["metadata"]
    assert b2share["creators"][0]["person_or_org"]["identifiers"] == [{"scheme": "orcid", "identifier": ID}]
    assert "identifiers" not in b2share["creators"][1]["person_or_org"]
    assert b2share["subjects"] == [{"subject": "deer"}, {"subject": "fox"}]
    assert "keywords" not in build_zenodo_metadata(
        title="T", description="D", authors=authors, license_id="CC-BY-4.0", communities=None, related_identifier_url=None,
    )


def test_the_editor_of_an_ai_dataset_keeps_them_in_data_yaml_and_refuses_a_wrong_orcid(tmp_path):
    source = tmp_path / "dataset"
    shutil.copytree(ULTRALYTICS, source)
    with _client() as client:
        found = client.post("/api/yolo/resolve-local-source", json={"path": str(source)}).json()
        working, task = found["workingDir"], found["taskId"]
        assert client.post("/api/yolo/update-data-yaml", json=_edited(working, task)).status_code == 200

        fields = client.get("/api/yolo/data-yaml-fields", params={"path": working}).json()
        wrong = client.post("/api/yolo/update-data-yaml", json=_edited(working, task, authors=[{"name": "Jane", "orcid": "0000-0002-1825-0096"}]))

    assert fields["authors"] == [{"name": "Jane Doe", "affiliation": "Uni", "orcid": ID}]
    assert fields["keywords"] == ["camera-trap", "deer"]
    saved = yaml.safe_load((Path(working) / "data.yaml").read_text(encoding="utf-8"))
    assert saved["authors"][0]["orcid"] == ID and saved["keywords"] == ["camera-trap", "deer"]
    assert wrong.status_code in (400, 422), wrong.text


def test_a_data_yaml_with_a_wrong_orcid_keeps_the_author_and_says_so(tmp_path):
    source = tmp_path / "dataset"
    shutil.copytree(ULTRALYTICS, source)
    data = yaml.safe_load((source / "data.yaml").read_text(encoding="utf-8"))
    data["authors"] = [{"name": "Jane Doe", "orcid": "nope"}]
    (source / "data.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with _client() as client:
        working = client.post("/api/yolo/resolve-local-source", json={"path": str(source)}).json()["workingDir"]
        fields = client.get("/api/yolo/data-yaml-fields", params={"path": working}).json()

    assert fields["authors"] == [{"name": "Jane Doe", "affiliation": ""}]
    assert any("ORCID of Jane Doe is left out" in w for w in fields["warnings"]), fields["warnings"]


def test_what_is_published_carries_them(tmp_path, monkeypatch):
    source = tmp_path / "dataset"
    shutil.copytree(ULTRALYTICS, source)
    seen = {}
    original = repositories.RecordSteps.upload

    async def upload(self, cfg, upload):
        await original(self, cfg, upload)
        seen[cfg["repo"]] = yaml.safe_load((upload.build_dir / "CITATION.cff").read_text(encoding="utf-8"))

    monkeypatch.setattr(repositories.RecordSteps, "upload", upload)
    with _client() as client:
        found = client.post("/api/yolo/resolve-local-source", json={"path": str(source)}).json()
        client.post("/api/yolo/update-data-yaml", json=_edited(found["workingDir"], found["taskId"]))
        client.post("/api/camtrapdp/generate-metadata", json={"input_dir": found["workingDir"], "product_type": "yolo"})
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
    citation = seen["zenodo"]
    assert citation["authors"][0]["orcid"] == f"https://orcid.org/{ID}"
    assert citation["keywords"] == ["camera-trap", "deer"]


def test_an_ai_model_has_them_too(tmp_path):
    from wildintel_publisher.modules.products.infrastructure import product
    folder = tmp_path / "model"
    (folder / "weights").mkdir(parents=True)
    (folder / "weights" / "m.pt").write_bytes(b"w")
    (folder / "model.yaml").write_text(yaml.safe_dump({
        "title": "M", "description": "D", "version": "1", "license": "MIT",
        "authors": [{"name": "Jane Doe", "orcid": ID}], "keywords": "detector, deer, Detector",
    }), encoding="utf-8")

    metadata = product.generate_metadata_json(product.AI_MODEL, folder)

    assert metadata["authors"] == [{"name": "Jane Doe", "orcid": ID}]
    assert metadata["keywords"] == ["detector", "deer"]


def test_the_authors_of_the_settings_take_an_orcid():
    from wildintel_publisher.modules.settings.infrastructure.schema import Author
    assert Author(name="Jane", orcid=f"https://orcid.org/{ID}").orcid == ID
    with pytest.raises(ValueError):
        Author(name="Jane", orcid="123")
