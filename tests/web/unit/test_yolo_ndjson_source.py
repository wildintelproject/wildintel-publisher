"""A YOLO dataset written as an Ultralytics NDJSON file: its images are downloaded from a server on this machine."""
import json
import shutil
from pathlib import Path

import pytest
import yaml

from tests.web.unit.test_yolo_zip_sources import _client, _resolve, _serving

EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "ai_datasets"
BASIC = EXAMPLES / "ultralytics" / "basic"


def _ndjson(address: str, *, change=lambda records: None) -> str:
    """The NDJSON of the example, its images pointing at ``address``."""
    records = [json.loads(line) for line in (EXAMPLES / "ndjson" / "basic" / "dataset.ndjson").read_text(encoding="utf-8").splitlines()]
    for record in records:
        if record["type"] == "image":
            record["url"] = f"{address}/images/{record['split']}/{record['file']}"
    change(records)
    return "\n".join(json.dumps(record) for record in records) + "\n"


def _resolved(tmp_path, change=lambda records: None, name="dataset.ndjson", source=None) -> dict:
    with _serving(BASIC) as address:
        (tmp_path / name).write_text(_ndjson(address, change=change), encoding="utf-8")
        return _resolve(_client(), source(address) if source else str(tmp_path / name))


def test_an_ndjson_file_gives_the_same_dataset_as_its_folders(tmp_path):
    found = _resolved(tmp_path)

    assert found["status"] == "valid", found
    dataset, working = Path(found["datasetDir"]), Path(found["workingDir"])
    for kind in ("images", "labels"):
        built = sorted(p.relative_to(dataset) for p in (dataset / kind).rglob("*") if p.is_file())
        original = sorted(p.relative_to(BASIC) for p in (BASIC / kind).rglob("*") if p.is_file())
        assert built == original
    for image in (BASIC / "images").rglob("*.jpg"):
        assert (dataset / image.relative_to(BASIC)).read_bytes() == image.read_bytes()
    for label in (BASIC / "labels").rglob("*.txt"):
        written = (dataset / label.relative_to(BASIC)).read_text(encoding="utf-8").split()
        original = label.read_text(encoding="utf-8").split()
        assert [round(float(v), 3) for v in written] == [round(float(v), 3) for v in original]
    data = yaml.safe_load((dataset / "data.yaml").read_text(encoding="utf-8"))
    assert data["names"] == {0: "deer", 1: "fox", 2: "bird"} and data["title"] == "Example Wildlife Detection Dataset"
    assert (working / "data.yaml").is_file()


def test_the_file_of_the_user_is_left_as_it_was(tmp_path):
    with _serving(BASIC) as address:
        file = tmp_path / "dataset.ndjson"
        file.write_text(_ndjson(address), encoding="utf-8")
        before = file.read_bytes()
        _resolve(_client(), str(file))
    assert file.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dataset.ndjson"]


def test_an_ndjson_file_at_an_address_is_read_too(tmp_path):
    with _serving(BASIC) as address:
        shared = tmp_path / "shared"
        shared.mkdir()
        (shared / "dataset.ndjson").write_text(_ndjson(address), encoding="utf-8")
        with _serving(shared) as there:
            found = _resolve(_client(), f"{there}/dataset.ndjson")
    assert found["status"] == "valid", found


def test_an_address_that_expired_is_told_without_its_secret(tmp_path):
    def sign(records):
        records[1]["file"] = "gone.jpg"
        records[1]["url"] = records[1]["url"].rsplit("/", 1)[0] + "/gone.jpg?signature=SECRET"

    found = _resolved(tmp_path, change=sign)

    assert found["status"] == "invalid"
    assert "gone.jpg" in found["error"] and "HTTP 404" in found["error"] and "SECRET" not in found["error"]


@pytest.mark.parametrize(("change", "says"), [
    (lambda r: r[0].update(task="segment"), "Only object detection"),
    (lambda r: r[0].pop("class_names"), "no class_names"),
    (lambda r: r[1].update(split="holdout"), "is not train, val or test"),
    (lambda r: r[1].update(file="../x.jpg"), "is not the name of a file"),
    (lambda r: r[1].pop("url"), "no web address"),
    (lambda r: r[1].update(annotations={"boxes": [[9, 0.5, 0.5, 0.1, 0.1]]}), "does not list"),
    (lambda r: r[1].update(annotations={"boxes": [[0, 1.5, 0.5, 0.1, 0.1]]}), "between 0 and 1"),
    (lambda r: r.append(dict(r[1])), "is twice in"),
    (lambda r: r.append({**r[1], "file": Path(r[1]["file"]).stem.upper() + ".png"}), "would share the label file"),
])
def test_what_is_not_a_detection_dataset_is_told(tmp_path, change, says):
    found = _resolved(tmp_path, change=change)
    assert found["status"] == "invalid" and says in found["error"], found


def test_valid_is_the_validation_split(tmp_path):
    def valid(records):
        for record in records:
            if record.get("split") == "val":
                record["split"] = "valid"

    found = _resolved(tmp_path, change=valid)
    assert found["status"] == "valid", found
    assert (Path(found["datasetDir"]) / "images" / "val").is_dir()


def test_a_file_that_is_not_ndjson_is_told(tmp_path):
    (tmp_path / "bad.ndjson").write_text("not json\n", encoding="utf-8")
    found = _resolve(_client(), str(tmp_path / "bad.ndjson"))
    assert found["status"] == "invalid" and "is not JSON" in found["error"]


def test_a_folder_with_one_ndjson_file_and_no_data_yaml_is_read_through_that_file(tmp_path):
    folder = tmp_path / "export"
    folder.mkdir()
    with _serving(BASIC) as address:
        (folder / "dataset.ndjson").write_text(_ndjson(address), encoding="utf-8")
        found = _resolve(_client(), str(folder))
    assert found["status"] == "valid", found
    assert (Path(found["datasetDir"]) / "images" / "train").is_dir()


def test_a_folder_with_several_ndjson_files_is_told_to_give_one(tmp_path):
    for name in ("a.ndjson", "b.ndjson"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    found = _resolve(_client(), str(tmp_path))
    assert found["status"] == "invalid" and "give the one to read" in found["error"] and "a.ndjson, b.ndjson" in found["error"]


def test_a_dataset_with_data_yaml_is_read_as_it_is_even_if_it_holds_an_ndjson_file(tmp_path):
    folder = tmp_path / "dataset"
    shutil.copytree(BASIC, folder)
    (folder / "dataset.ndjson").write_text("{}", encoding="utf-8")
    found = _resolve(_client(), str(folder))
    assert found["status"] == "valid" and Path(found["datasetDir"]) == folder, found


def test_the_picker_lists_ndjson_files_only_when_asked(tmp_path):
    from wildintel_publisher.modules.files.infrastructure.folder_browser import browse
    for name in ("a.zip", "b.ndjson", "c.txt"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert [f["name"] for f in browse(str(tmp_path), zips=True)["files"]] == ["a.zip"]
    assert [f["name"] for f in browse(str(tmp_path), zips=True, ndjson=True)["files"]] == ["a.zip", "b.ndjson"]
    assert "files" not in browse(str(tmp_path))


@pytest.mark.parametrize("number", [1.7, True])
def test_a_class_that_is_not_a_whole_number_is_told(tmp_path, number):
    found = _resolved(tmp_path, change=lambda r: r[1].update(annotations={"boxes": [[number, 0.5, 0.5, 0.1, 0.1]]}))
    assert found["status"] == "invalid" and "whole number" in found["error"], found
