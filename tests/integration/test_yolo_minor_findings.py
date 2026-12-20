"""Images that share a name, files named like the app's own inside a folder, and addresses with a password."""
import json
from pathlib import Path

from PIL import Image

from wildintel_publisher.modules.products.domain.yolo_source import without_credentials
from wildintel_publisher.modules.products.infrastructure import common, yolo_adapter


def test_images_that_share_a_name_are_all_listed_with_their_boxes(tmp_path: Path):
    for split in ("train", "val"):
        (tmp_path / "images" / split).mkdir(parents=True)
        Image.new("RGB", (8, 8)).save(tmp_path / "images" / split / "a.jpg")
    Image.new("RGB", (8, 8)).save(tmp_path / "images" / "train" / "a.png")
    (tmp_path / "labels" / "train").mkdir(parents=True)
    (tmp_path / "labels" / "train" / "a.txt").write_text("0 0.5 0.5 0.1 0.1\n")
    (tmp_path / "data.yaml").write_text("train: images/train\nval: images/val\nnc: 1\nnames: [fox]\n")

    assert yolo_adapter.split_image_counts(tmp_path)["train"] == 2
    yolo_adapter.write_hf_metadata_jsonl(tmp_path)

    rows = [json.loads(line) for line in (tmp_path / "images" / "train" / "metadata.jsonl").read_text().splitlines()]
    assert [(r["file_name"], "objects" in r) for r in rows] == [("a.jpg", True), ("a.png", True)]


def test_a_file_of_a_folder_named_like_one_of_the_apps_has_its_checksum(tmp_path: Path):
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "metadata.json").write_text("{}")
    (tmp_path / "metadata.json").write_text("{}")

    common.write_checksums(tmp_path)

    listing = next(tmp_path.glob("checksums*")).read_text()
    assert "images/metadata.json" in listing
    assert "  metadata.json" not in listing


def test_the_password_of_an_address_is_not_kept():
    assert without_credentials("https://me:secret@example.org:8443/a.zip?v=1") == "https://example.org:8443/a.zip?v=1"
    assert without_credentials("/home/me/data") == "/home/me/data"
