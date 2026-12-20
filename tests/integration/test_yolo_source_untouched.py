"""Preparing a YOLO export again never writes into the dataset it was linked from."""
from pathlib import Path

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
