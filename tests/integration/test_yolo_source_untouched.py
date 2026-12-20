"""Preparing a YOLO export again never writes into the dataset it was linked from."""
from pathlib import Path

import pytest
from PIL import Image

from wildintel_publisher.modules.products.infrastructure import yolo_adapter


def test_preparing_twice_leaves_the_datasets_own_metadata_jsonl(tmp_path: Path):
    source, export = tmp_path / "source", tmp_path / "export"
    for split in ("train", "val"):
        (source / "images" / split).mkdir(parents=True)
        Image.new("RGB", (8, 8)).save(source / "images" / split / "a.jpg")
    (source / "data.yaml").write_text("train: images/train\nval: images/val\nnc: 1\nnames: [fox]\n")
    own = source / "images" / "train" / "metadata.jsonl"
    own.write_text("the authors'\n")

    for _ in range(2):
        export.mkdir(exist_ok=True)
        (export / "data.yaml").write_text((source / "data.yaml").read_text())
        yolo_adapter._copy_splits(source, export, "images")
        yolo_adapter.write_hf_metadata_jsonl(export)

    assert own.read_text() == "the authors'\n"
    assert (export / "images" / "train" / "SOURCE_metadata.jsonl").read_text() == "the authors'\n"
    assert "a.jpg" in (export / "images" / "train" / "metadata.jsonl").read_text()


def test_hidden_files_and_the_leftovers_of_a_mac_are_not_published(tmp_path: Path):
    source, export = tmp_path / "source", tmp_path / "export"
    for split in ("train", "val"):
        (source / "images" / split).mkdir(parents=True)
        Image.new("RGB", (8, 8)).save(source / "images" / split / "a.jpg")
        (source / "images" / split / "._a.jpg").write_bytes(b"resource fork")
    (source / "data.yaml").write_text("train: images/train\nval: images/val\nnc: 1\nnames: [fox]\n")
    for private in (".env", "__MACOSX/x", "notes/.DS_Store", "notes/read.txt", "additional_info/.secret"):
        (source / private).parent.mkdir(exist_ok=True)
        (source / private).write_text("x")
    export.mkdir()

    yolo_adapter._copy_splits(source, export, "images")
    yolo_adapter.copy_extra_files(source, export, own_metadata_json=True)

    published = {p.relative_to(export).as_posix() for p in export.rglob("*") if p.is_file()}
    assert published == {"images/train/a.jpg", "images/val/a.jpg", "additional_info/notes/read.txt"}
    assert {p.name for p in yolo_adapter._media_files(source)} == {"a.jpg"}
    assert yolo_adapter.check_dataset(source) == [
        "notes/ will be published inside additional_info/ (not in the dataset's root).",
    ]


def test_what_is_outside_the_splits_is_warned_about(tmp_path: Path):
    source = tmp_path / "source"
    for split in ("train", "val"):
        (source / "images" / split).mkdir(parents=True)
        Image.new("RGB", (8, 8)).save(source / "images" / split / "a.jpg")
    (source / "data.yaml").write_text("train: images/train\nval: images/val\nnc: 1\nnames: [fox]\n")
    (source / "images" / "extra").mkdir()
    (source / "images" / "extra" / "u.jpg").write_bytes(b"x")
    (source / "labels").mkdir()
    (source / "labels" / "old.txt").write_text("x")
    (source / "labels" / "train.cache").write_text("Ultralytics makes it")

    warnings = [w for w in yolo_adapter.check_dataset(source) if "will not be published" in w]

    assert warnings == [
        "images/extra/, labels/old.txt will not be published: only the train, val and test folders of images/ and labels/ are.",
    ]


def test_the_labels_of_a_split_with_no_images_are_checked_too(tmp_path: Path):
    source = tmp_path / "source"
    for split in ("train", "val"):
        (source / "images" / split).mkdir(parents=True)
        Image.new("RGB", (8, 8)).save(source / "images" / split / "a.jpg")
    (source / "data.yaml").write_text("train: images/train\nval: images/val\nnc: 1\nnames: [fox]\n")
    (source / "labels" / "test").mkdir(parents=True)
    (source / "labels" / "test" / "x.txt").write_text("7 0.5 0.5 0.1 0.1\n")

    with pytest.raises(yolo_adapter.InvalidProduct, match="labels/test/x.txt"):
        yolo_adapter.check_dataset(source)

    (source / "labels" / "test" / "x.txt").write_text("0 0.5 0.5 0.1 0.1\n")

    assert any("have no matching image" in w or "no image" in w for w in yolo_adapter.check_dataset(source))
