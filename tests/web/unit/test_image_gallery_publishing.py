"""An image gallery, from a folder of images to what each repository would upload. Dry runs, so nothing leaves the computer."""
import time
import zipfile
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from PIL import Image

import wildintel_publisher.entrypoints.wiring.products  # noqa: F401  (registers the adapters)
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import shard_large_folders
from wildintel_publisher.modules.publishing.application import repositories
from wildintel_publisher.shared.errors import InvalidProduct

CARD = {
    "title": "Toy gallery", "description": "Some pictures.", "version": 1.0, "license": "CC-BY-4.0",
    "authors": [{"name": "Jane Doe", "affiliation": "Test Org"}],
}


def _image(path: Path, *, gps: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (4, 4), "green")
    exif = Image.Exif()
    if gps:
        exif[0x8825] = {1: "N", 2: (37.0, 0.0, 0.0)}
    image.save(path, exif=exif)


def _write_gallery(root: Path, **changes) -> Path:
    _image(root / "images" / "a.jpg")
    _image(root / "images" / "night" / "b.png")
    (root / "notes.txt").write_text("not an image", encoding="utf-8")
    (root / "gallery.yaml").write_text(yaml.safe_dump({**CARD, **changes}), encoding="utf-8")
    return root


def _publish(client: TestClient, folder: Path, repos: list[dict]) -> dict:
    task = client.post("/api/publish/start", json={
        "input_dir": str(folder), "version": "1.0", "dry_run": True, "repos": repos,
    }).json()["task_id"]
    for _ in range(500):
        status = client.get(f"/api/publish/{task}").json()
        if status["status"] != "running":
            return status
        time.sleep(0.02)
    raise AssertionError("did not finish")


def test_the_metadata_is_read_from_gallery_yaml(tmp_path):
    metadata = product.generate_metadata_json(product.IMAGE_GALLERY, _write_gallery(tmp_path / "gallery"))

    assert (metadata["title"], metadata["version"], metadata["license"]["id"]) == ("Toy gallery", "1.0", "CC-BY-4.0")
    assert product.missing_required_fields(metadata) == []


def test_a_misspelt_key_or_no_images_is_refused(tmp_path):
    with pytest.raises(InvalidProduct):
        product.generate_metadata_json(product.IMAGE_GALLERY, _write_gallery(tmp_path / "wrong", titel="x"))
    (tmp_path / "empty").mkdir()
    (tmp_path / "empty" / "gallery.yaml").write_text(yaml.safe_dump(CARD), encoding="utf-8")
    with pytest.raises(InvalidProduct, match="no images"):
        product.generate_metadata_json(product.IMAGE_GALLERY, tmp_path / "empty")


@pytest.mark.parametrize("order", [("hfh", "zenodo", "b2share"), ("zenodo", "hfh", "b2share")])
def test_every_repository_gets_all_the_images(tmp_path, monkeypatch, order):
    from wildintel_publisher.web.main import app
    folder = _write_gallery(tmp_path / "gallery")
    product.generate_metadata_json(product.IMAGE_GALLERY, folder)
    images: dict[str, list[str]] = {}
    cards: dict[str, str] = {}
    hfh_upload, record_upload = repositories.HfhSteps.upload, repositories.RecordSteps.upload

    async def to_hub(self, cfg, upload):
        await hfh_upload(self, cfg, upload)
        files = [p.relative_to(upload.build_dir).as_posix() for p in upload.build_dir.rglob("*") if p.is_file()]
        assert "notes.txt" not in files and not [f for f in files if f.endswith(".zip")]
        images["hfh"] = sorted(f for f in files if f.startswith("images/"))
        cards["hfh"] = (upload.build_dir / "README.md").read_text(encoding="utf-8")

    async def to_record(self, cfg, upload):
        await record_upload(self, cfg, upload)
        with zipfile.ZipFile(upload.build_dir / "image_gallery.zip") as zf:
            assert "gallery.yaml" in zf.namelist()
            images[cfg["repo"]] = sorted(n for n in zf.namelist() if n.startswith("images/"))
        cards[cfg["repo"]] = (upload.build_dir / "README.md").read_text(encoding="utf-8")

    monkeypatch.setattr(repositories.HfhSteps, "upload", to_hub)
    monkeypatch.setattr(repositories.RecordSteps, "upload", to_record)
    with TestClient(app) as client:
        status = _publish(client, folder, [
            {"repo": r, "repo_id": "me/gallery", "environment": "sandbox", "community_id": "c",
             "output_dir": str(tmp_path / "out" / r)} for r in order
        ])

    assert status["status"] == "done", status
    assert status["repos"]["hfh"]["repo_url"] == "https://huggingface.co/datasets/me/gallery"
    for repo in order:
        assert images[repo] == ["images/a.jpg", "images/night/b.png"], repo
        assert "A gallery of 2 images" in cards[repo], repo


def test_a_plain_folder_of_images_is_enough_and_is_not_touched(tmp_path):
    from wildintel_publisher.web.main import app
    folder = tmp_path / "photos"
    _image(folder / "one.jpg", gps=True)
    _image(folder / "trip" / "two.jpg")
    (folder / "readme.txt").write_text("x", encoding="utf-8")
    before = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))

    with TestClient(app) as client:
        source = client.post("/api/image-gallery/resolve-source", json={"path": str(folder)}).json()
        assert source["status"] == "valid", source
        working = source["workingDir"]
        shown = client.get("/api/image-gallery/card", params={"path": working}).json()
        assert (shown["images"]["count"], shown["images"]["with_gps"]) == (2, 1)
        saved = client.post("/api/image-gallery/update-card", json={
            "input_dir": working, "card": {**CARD, "version": "1.0"},
        })
        assert saved.status_code == 200, saved.text

    assert (Path(working) / "images" / "trip" / "two.jpg").is_file()
    assert product.generate_metadata_json(product.IMAGE_GALLERY, Path(working))["title"] == "Toy gallery"
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")) == before


def test_a_zip_of_images_is_taken_and_one_without_is_refused(tmp_path):
    from wildintel_publisher.web.main import app
    _image(tmp_path / "pic.jpg")
    with zipfile.ZipFile(tmp_path / "good.zip", "w") as zf:
        zf.write(tmp_path / "pic.jpg", "holiday/pic.jpg")
    with zipfile.ZipFile(tmp_path / "bad.zip", "w") as zf:
        zf.writestr("a.txt", "x")

    with TestClient(app) as client:
        good = client.post("/api/image-gallery/resolve-source", json={"path": str(tmp_path / "good.zip")}).json()
        bad = client.post("/api/image-gallery/resolve-source", json={"path": str(tmp_path / "bad.zip")}).json()

    assert good["status"] == "valid", good
    assert (Path(good["workingDir"]) / "images" / "pic.jpg").is_file()
    assert bad["status"] == "invalid" and "no images" in bad["error"]


def test_a_folder_with_too_many_images_is_spread_for_the_hub(tmp_path):
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        _image(tmp_path / "images" / name)

    assert shard_large_folders(tmp_path, max_files=2) == ["images"]

    spread = list((tmp_path / "images").rglob("*.jpg"))
    assert len(spread) == 3 and all(p.parent.parent == tmp_path / "images" for p in spread)


def test_the_wizard_can_ask_how_complete_a_gallery_is(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_gallery(tmp_path / "toy", credit="Photos: the team")

    with TestClient(app) as client:
        shown = client.get("/api/product/completeness", params={"path": str(folder), "product_type": "image_gallery"})
        assert shown.status_code == 200, shown.text
        body = shown.json()
        levels = {item["level"]: item for item in body["levels"]}
        assert levels["required"]["met"] == levels["required"]["total"]
        assert levels["advanced"]["met"] < levels["advanced"]["total"]
        assert {"level", "key", "label", "present"} == set(body["findings"][0])
        assert any(f["key"] == "credit" and f["present"] for f in body["findings"])
        assert any(f["key"] == "ethics" and not f["present"] for f in body["findings"])

        # A type with no checks answers none, and a folder that is not a product answers 400.
        assert client.get("/api/product/completeness", params={"path": str(folder), "product_type": "camtrapdp"}).json() == {"levels": [
            {"level": level, "met": 0, "total": 0} for level in ("required", "recommended", "advanced")], "findings": []}
        missing = client.get("/api/product/completeness", params={"path": str(tmp_path / "none"), "product_type": "image_gallery"})
        assert missing.status_code == 400


def test_the_source_step_offers_the_checks_of_a_gallery_and_runs_them(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_gallery(tmp_path / "toy", privacy={"coordinates": "omitted"})
    _image(folder / "images" / "located.jpg", gps=True)
    (folder / "catalog.csv").write_text("filename,title\nimages/a.jpg,A\nimages/gone.jpg,Gone\n", encoding="utf-8")

    with TestClient(app) as client:
        offered = client.get("/api/product/source-checks", params={"product_type": "image_gallery"})
        assert offered.status_code == 200, offered.text
        ids = [c["id"] for c in offered.json()]
        assert ids[:3] == ["catalog_rows", "catalog_coverage", "image_ids"] and "gps_privacy" in ids
        assert all({"id", "label", "description", "unit", "default"} == set(c) for c in offered.json())
        # What shows the exact position of an image the privacy says is not published stops the publication, unless the user relaxes it.
        assert {c["id"]: c["default"] for c in offered.json() if c["default"] != "warn"} == {"gps_privacy": "must"}
        # A type without checks offers none, and a type that is not one is refused.
        assert client.get("/api/product/source-checks", params={"product_type": "yolo"}).json() == []
        assert client.get("/api/product/source-checks", params={"product_type": "nothing"}).status_code == 400

        ran = client.post("/api/product/run-source-checks", json={
            "product_type": "image_gallery", "input_dir": str(folder), "checks": ["catalog_rows", "catalog_coverage", "gps_privacy", "image_ids", "nope"],
        })
        assert ran.status_code == 200, ran.text
        answers = {r["check"]: r for r in ran.json()["results"]}
        assert list(answers) == ["catalog_rows", "catalog_coverage", "gps_privacy", "image_ids"]  # an id that is not one is left out
        assert (answers["catalog_rows"]["ok"], answers["catalog_rows"]["failures"]) == (False, ["images/gone.jpg"])
        assert answers["catalog_coverage"]["ok"] is False and answers["catalog_coverage"]["total"] == 2
        assert (answers["gps_privacy"]["ok"], answers["gps_privacy"]["failures"]) == (False, ["images/located.jpg"])
        assert answers["image_ids"]["ok"] is True and answers["image_ids"]["message"] == "Passed."
        assert ran.json()["report_id"] is None

        # A folder that is not a gallery is refused with what is wrong.
        refused = client.post("/api/product/run-source-checks", json={"product_type": "image_gallery", "input_dir": str(tmp_path / "none"), "checks": ["catalog_rows"]})
        assert refused.status_code == 400


def test_the_catalog_of_the_folder_reaches_the_editor_and_what_it_writes_is_checked(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_gallery(tmp_path / "toy")
    (folder / "catalog.csv").write_text("filename,title\na.jpg,A picture\n", encoding="utf-8")
    original = (folder / "catalog.csv").read_text(encoding="utf-8")

    with TestClient(app) as client:
        source = client.post("/api/image-gallery/resolve-source", json={"path": str(folder)}).json()
        working = source["workingDir"]
        shown = client.get("/api/image-gallery/catalog", params={"path": working}).json()
        assert shown["rows"] == [{"filename": "a.jpg", "title": "A picture"}]
        assert shown["images"] == ["a.jpg", "night/b.png"]
        assert "alt_text" in shown["known"]

        saved = client.post("/api/image-gallery/update-catalog", json={"input_dir": working, "rows": [
            {"filename": "a.jpg", "title": "Changed", "tags": " "}, {"filename": "night/b.png", "alt_text": "A night"}, {"filename": "x.png"},
        ]})
        assert saved.status_code == 200, saved.text
        text = (Path(working) / "catalog.csv").read_text(encoding="utf-8")
        assert text.splitlines()[0] == "filename,title,alt_text" and "x.png" not in text
        assert client.get("/api/image-gallery/catalog", params={"path": working}).json()["rows"][1] == {"filename": "night/b.png", "alt_text": "A night"}

        refused = client.post("/api/image-gallery/update-catalog", json={"input_dir": working, "rows": [{"filename": "a.jpg", "latitude": "95"}]})
        assert refused.status_code == 400 and "between -90 and 90" in refused.text
        assert (Path(working) / "catalog.csv").read_text(encoding="utf-8") == text

        cleared = client.post("/api/image-gallery/update-catalog", json={"input_dir": working, "rows": [{"filename": "a.jpg"}]})
        assert cleared.status_code == 200
        assert not (Path(working) / "catalog.csv").exists()
        assert client.get("/api/image-gallery/catalog", params={"path": working}).json()["rows"] == []

    assert (folder / "catalog.csv").read_text(encoding="utf-8") == original  # the folder of the author is never written


def test_a_folder_with_a_catalog_that_is_not_valid_is_refused_with_what_is_wrong(tmp_path):
    from wildintel_publisher.web.main import app
    folder = _write_gallery(tmp_path / "toy")
    (folder / "catalog.csv").write_text("filename,colour\na.jpg,red\n", encoding="utf-8")
    with TestClient(app) as client:
        source = client.post("/api/image-gallery/resolve-source", json={"path": str(folder)}).json()
    assert source["status"] == "invalid" and "not known: colour" in source["error"]
