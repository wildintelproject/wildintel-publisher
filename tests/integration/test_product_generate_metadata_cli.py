"""Regression test for 'product generate-metadata': the command used to
crash with an uncaught TypeError when the underlying product had no
detectable license (metadata['license'] is None, but the command indexed
into it unconditionally) — see wildintel_publisher/commands/product.py."""
from pathlib import Path

import yaml
from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli.app import app

runner = CliRunner()


def _write_yolo_dataset_without_license(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val"):
        split_dir = root / "images" / split
        split_dir.mkdir(parents=True, exist_ok=True)
        (split_dir / "img0.jpg").write_bytes(b"fake-image-bytes")

    data = {"train": "images/train", "val": "images/val", "nc": 1, "names": ["cat"]}
    (root / "data.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return root


def test_generate_metadata_does_not_crash_when_license_is_missing(tmp_path):
    input_dir = _write_yolo_dataset_without_license(tmp_path / "yolo_dataset")

    result = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "yolo",
    ])

    assert result.exit_code == 0, result.output
    assert "license: None" in result.output
    assert "Missing required field(s):" in result.output
    assert "license" in result.output
    assert "title" in result.output
    assert "authors" in result.output


def test_generate_metadata_anonymizes_coordinates_when_requested(camtrapdp_dir):
    input_dir = camtrapdp_dir("trapper_out")
    with (input_dir / "deployments.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("deploymentID,latitude,longitude\nd1,41.123456,-3.987654\n")

    result = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp",
        "--anonymize-coordinates", "--coordinate-decimals", "1", "--in-place",
    ])

    assert result.exit_code == 0, result.output
    assert (input_dir / "deployments.csv").read_text(encoding="utf-8") == (
        "deploymentID,latitude,longitude\nd1,41.1,-4.0\n"
    )


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def exact_coordinates(input_dir):
    with (input_dir / "deployments.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("deploymentID,latitude,longitude\nd1,41.123456,-3.987654\n")
    (input_dir / "images").mkdir(exist_ok=True)
    (input_dir / "images" / "a.jpg").write_bytes(b"image")


def test_the_original_is_not_rewritten_unless_it_is_asked_for(camtrapdp_dir):
    input_dir = camtrapdp_dir("trapper_out")
    exact_coordinates(input_dir)
    before = snapshot(input_dir)

    for option in ("--anonymize-coordinates", "--randomize-media-ids"):
        result = runner.invoke(app, ["product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp", option])
        assert result.exit_code == 1 and "--work-dir" in result.output and "--in-place" in result.output
    assert snapshot(input_dir) == before


def test_with_a_work_dir_everything_is_done_on_a_copy(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out")
    exact_coordinates(input_dir)
    before = snapshot(input_dir)
    work = tmp_path / "work"

    result = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp", "--work-dir", str(work),
        "--anonymize-coordinates", "--coordinate-decimals", "1", "--randomize-media-ids", "--media-id-domain", "trapper.test",
    ])

    assert result.exit_code == 0, result.output
    assert snapshot(input_dir) == before, "the original is byte for byte what it was"
    assert (work / "metadata.json").is_file()
    assert "41.1,-4.0" in (work / "deployments.csv").read_text(encoding="utf-8")
    assert (work / "images" / "a.jpg").read_bytes() == b"image", "the images are there, linked"
    assert "".join(result.output.split()).count(str(work)) >= 1 and "wasnotchanged" in "".join(result.output.split())


def test_what_was_done_is_said_in_the_copy_and_nowhere_else(camtrapdp_dir, tmp_path):
    import json
    input_dir = camtrapdp_dir("trapper_out")
    exact_coordinates(input_dir)
    work = tmp_path / "work"
    runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp", "--work-dir", str(work),
        "--anonymize-coordinates", "--coordinate-decimals", "1",
    ])
    done = json.loads((work / "datapackage.json").read_text(encoding="utf-8"))["wildintelPublisher"]["preprocessing"]
    assert done == {"coordinates_rounded_decimals": 1}
    assert "wildintelPublisher" not in (input_dir / "datapackage.json").read_text(encoding="utf-8")


def test_a_work_dir_with_something_in_it_is_never_emptied(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out")
    work = tmp_path / "work"
    work.mkdir()
    (work / "keep.txt").write_text("mine", encoding="utf-8")
    result = runner.invoke(app, ["product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp", "--work-dir", str(work)])
    assert result.exit_code == 1 and (work / "keep.txt").read_text(encoding="utf-8") == "mine"


def test_a_work_dir_inside_the_package_is_refused(camtrapdp_dir):
    input_dir = camtrapdp_dir("trapper_out")
    result = runner.invoke(app, ["product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp", "--work-dir", str(input_dir / "work")])
    assert result.exit_code == 1 and not (input_dir / "work").exists()


def test_generate_metadata_leaves_coordinates_untouched_by_default(camtrapdp_dir):
    input_dir = camtrapdp_dir("trapper_out")
    with (input_dir / "deployments.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("deploymentID,latitude,longitude\nd1,41.123456,-3.987654\n")

    result = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "camtrapdp",
    ])

    assert result.exit_code == 0, result.output
    assert "41.123456" in (input_dir / "deployments.csv").read_text(encoding="utf-8")
