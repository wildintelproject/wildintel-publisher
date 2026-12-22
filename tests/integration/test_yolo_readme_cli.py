"""Integration tests proving Zenodo/B2SHARE also render a YOLO-specific
README (not Camtrap DP's) for a YOLO product — see
ProductAdapter.readme_context (repo/product_type pick the README templates directly). HFH's own equivalent
is covered by test_yolo_hfh_pipeline_cli.py; this file only needs to reach
'prepare' (where README.md gets written), not a full upload."""
from pathlib import Path

import yaml
from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli.app import app

runner = CliRunner()


def _write_yolo_dataset(root: Path, **extra) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val"):
        split_dir = root / "images" / split
        split_dir.mkdir(parents=True, exist_ok=True)
        (split_dir / "img0.jpg").write_bytes(b"fake-image-bytes")

    data = {
        "train": "images/train", "val": "images/val", "nc": 2, "names": ["cat", "dog"],
        "title": "Test YOLO Dataset", "description": "A test object-detection dataset.",
        "version": "1.0", "license": "MIT",
        "authors": [{"name": "Jane Doe", "affiliation": "Test Org"}],
        **extra,
    }
    (root / "data.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return root


def _generate_metadata(input_dir: Path) -> None:
    result = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "yolo",
    ])
    assert result.exit_code == 0, result.output


def _assert_yolo_readme(output_dir: Path) -> None:
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "YOLO" in readme
    assert "2 classes: cat, dog" in readme
    assert "Camtrap DP" not in readme
    assert "datapackage.json" not in readme


def test_zenodo_prepare_self_contained_renders_the_yolo_readme(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    output_dir = tmp_path / "zenodo_out"
    _generate_metadata(input_dir)

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
    ])

    assert result.exit_code == 0, result.output
    _assert_yolo_readme(output_dir)
    assert "self-contained" in (output_dir / "README.md").read_text(encoding="utf-8").lower()


def test_zenodo_prepare_without_self_contained_still_bundles_the_whole_dataset(tmp_path):
    """Mirror and Link are the same thing for YOLO (see
    ProductAdapter.always_mirror) — no metadata-only export."""
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    output_dir = tmp_path / "zenodo_out"
    _generate_metadata(input_dir)

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
    ])

    assert result.exit_code == 0, result.output
    _assert_yolo_readme(output_dir)
    assert "self-contained" in (output_dir / "README.md").read_text(encoding="utf-8").lower()
    zips = sorted(p.name for p in output_dir.glob("*.zip"))
    assert zips == ["yolo.zip"]
    assert sorted(p.name for p in output_dir.iterdir()) == sorted(
        [
            "CITATION.cff", "LICENSE", "README.md", "checksums-sha256.txt", "metadata.json", "yolo-source.json", *zips,
            # what every YOLO record gets beside its README, whatever data.yaml says
            "data_dictionary.md", "quality_report.md", "dataset_metadata.json",
        ],
    )
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert all(f"`{name}`" in readme for name in zips)  # the README lists every archive


def test_b2share_prepare_self_contained_renders_the_yolo_readme(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    output_dir = tmp_path / "b2share_out"
    _generate_metadata(input_dir)

    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
    ])

    assert result.exit_code == 0, result.output
    _assert_yolo_readme(output_dir)
    assert "self-contained" in (output_dir / "README.md").read_text(encoding="utf-8").lower()
    assert not (output_dir / "images").exists()  # bundled inside the zip, loose copy removed
    assert (output_dir / "yolo.zip").is_file()


def test_b2share_prepare_without_self_contained_still_bundles_the_whole_dataset(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    output_dir = tmp_path / "b2share_out"
    _generate_metadata(input_dir)

    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
    ])

    assert result.exit_code == 0, result.output
    _assert_yolo_readme(output_dir)
    assert (output_dir / "yolo.zip").is_file()
    assert not (output_dir / "images").exists()


def test_hfh_prepare_link_mode_still_ships_the_images(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    output_dir = tmp_path / "hfh_out"
    _generate_metadata(input_dir)

    result = runner.invoke(app, [
        "hfh", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--link-images",
    ])

    assert result.exit_code == 0, result.output
    assert (output_dir / "images" / "train" / "img0.jpg").is_file()


def test_hfh_prepare_writes_the_documents_in_their_own_folder_and_the_readme_lists_them(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    output_dir = tmp_path / "hfh_out"
    _generate_metadata(input_dir)

    result = runner.invoke(app, ["hfh", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    folder = output_dir / "documentation"
    assert {p.name for p in folder.iterdir()} == {"data_dictionary.md", "quality_report.md", "dataset_metadata.json"}
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "In the `documentation/` folder, the export has:" in readme
    assert "- `documentation/quality_report.md`" in readme


def test_readme_has_statistics_and_points_contributing_at_the_datasets_homepage(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    data = yaml.safe_load((input_dir / "data.yaml").read_text(encoding="utf-8"))
    data["homepage"] = "https://example.org/my-yolo"
    (input_dir / "data.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    labels_dir = input_dir / "labels" / "train"
    labels_dir.mkdir(parents=True)
    (labels_dir / "img0.txt").write_text("1 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    _generate_metadata(input_dir)

    for repo in ("hfh", "zenodo", "b2share"):
        output_dir = tmp_path / f"{repo}_out"
        result = runner.invoke(app, [repo, "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])
        assert result.exit_code == 0, result.output
        readme = (output_dir / "README.md").read_text(encoding="utf-8")
        assert "| train | 1 | 1 | 1 |" in readme
        assert "| val | 1 | 0 | 0 |" in readme
        assert "| dog | 1 |" in readme
        assert "welcome at https://example.org/my-yolo" in readme
        assert "wildintel-publisher/issues" not in readme


def test_readme_omits_contributing_without_a_homepage(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    _generate_metadata(input_dir)
    output_dir = tmp_path / "zenodo_out"

    result = runner.invoke(app, ["zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "## Contributing" not in readme
    assert "This dataset has no label files." in readme


def test_hfh_readme_has_no_hugging_face_repository_section(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    _generate_metadata(input_dir)
    output_dir = tmp_path / "hfh_out"

    result = runner.invoke(app, ["hfh", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert "## Hugging Face repository" not in (output_dir / "README.md").read_text(encoding="utf-8")


def test_hfh_prepare_shards_a_split_over_the_per_folder_limit(tmp_path, monkeypatch):
    from wildintel_publisher.modules.products.infrastructure import yolo_adapter

    monkeypatch.setattr(yolo_adapter, "HFH_MAX_FILES_PER_DIRECTORY", 1)
    shard = yolo_adapter.shard_large_splits
    monkeypatch.setattr(yolo_adapter, "shard_large_splits", lambda d: shard(d, max_files=1))
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    (input_dir / "images" / "train" / "img1.jpg").write_bytes(b"fake-image-bytes")
    _generate_metadata(input_dir)
    output_dir = tmp_path / "hfh_out"

    result = runner.invoke(app, ["hfh", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    # metadata.jsonl (write_hf_metadata_jsonl) is the one loose file that's
    # meant to stay directly under images/<split>/, never sharded — it's a
    # small manifest, not an image subject to Hugging Face Hub's per-folder
    # file-count limit, and its own file_name entries already point into the
    # bucket subfolders for the images they describe.
    assert [p.name for p in (output_dir / "images" / "train").iterdir() if p.is_file()] == ["metadata.jsonl"]
    assert "hash-named subfolders" in (output_dir / "README.md").read_text(encoding="utf-8")
    assert (input_dir / "images" / "train" / "img1.jpg").is_file()  # the source is never touched


def test_zenodo_prepare_refuses_a_yolo_file_over_the_per_file_limit(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    _generate_metadata(input_dir)

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(tmp_path / "out"),
        "--max-zip-file", "0.000001",
    ])

    assert result.exit_code != 0
    assert "per file" in " ".join(result.output.split())


def test_zenodo_prepare_zips_the_dataset_where_it_is_and_leaves_it_untouched(tmp_path):
    import zipfile

    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    _generate_metadata(input_dir)
    before = sorted(p.relative_to(input_dir).as_posix() for p in input_dir.rglob("*"))
    output_dir = tmp_path / "out"

    result = runner.invoke(app, ["zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    with zipfile.ZipFile(output_dir / "yolo.zip") as zf:
        assert {"data.yaml", "images/train/img0.jpg", "images/val/img0.jpg"} <= set(zf.namelist())
    assert sorted(p.relative_to(input_dir).as_posix() for p in input_dir.rglob("*")) == before


def test_zenodo_prepare_does_not_build_the_zip_of_a_yolo_dataset_that_cannot_fit(tmp_path):
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset")
    _generate_metadata(input_dir)
    output_dir = tmp_path / "out"

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--max-zip-file", "0.000001",
    ])

    assert result.exit_code != 0
    assert not (output_dir / "yolo.zip").exists()


def _prepared_readme(tmp_path: Path, repo: str, **extra) -> str:
    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset", **extra)
    _generate_metadata(input_dir)
    output_dir = tmp_path / f"{repo}_out"
    result = runner.invoke(app, [repo, "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])
    assert result.exit_code == 0, result.output
    return (output_dir / "README.md").read_text(encoding="utf-8")


def test_the_readme_shows_the_limitations_the_dataset_says_before_the_generic_text(tmp_path):
    readme = _prepared_readme(tmp_path, "zenodo", limitations="Synthetic data only: do not train a real detector with it.")

    section = readme.split("## Limitations and ethical considerations", 1)[1]
    assert section.index("Synthetic data only: do not train a real detector with it.") < section.index("Before using this dataset")


def test_the_readme_has_no_limitations_text_of_its_own_when_the_dataset_says_none(tmp_path):
    readme = _prepared_readme(tmp_path, "zenodo")

    section = readme.split("## Limitations and ethical considerations", 1)[1]
    assert section.lstrip().startswith("Before using this dataset")


def test_the_readme_of_a_zenodo_or_b2share_record_does_not_say_only_the_archive_is_published(tmp_path):
    for repo in ("zenodo", "b2share"):
        readme = _prepared_readme(tmp_path / repo, repo)

        assert "makes up the record" not in readme
        assert "documents listed under *Documentation* below" in readme



def test_an_author_with_given_and_family_names_goes_through_metadata_and_the_zenodo_export(tmp_path):
    """The names apart travel from data.yaml to metadata.json, to the creators of Zenodo and to CITATION.cff, with the ORCID."""
    import json

    input_dir = _write_yolo_dataset(tmp_path / "yolo_dataset", authors=[
        {"given_names": "Ana María", "family_names": "López Pérez", "affiliation": "UHU", "orcid": "0000-0002-1825-0097"},
        {"name": "Wildlife Team"},
    ])
    output_dir = tmp_path / "zenodo_out"
    _generate_metadata(input_dir)

    authors = json.loads((input_dir / "metadata.json").read_text(encoding="utf-8"))["authors"]
    assert authors[0]["given_names"] == "Ana María" and authors[0]["family_names"] == "López Pérez"
    assert authors[0]["name"] == "Ana María López Pérez" and "given_names" not in authors[1]

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
    ])
    assert result.exit_code == 0, result.output
    citation = yaml.safe_load((output_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert citation["authors"][0] == {
        "given-names": "Ana María", "family-names": "López Pérez", "affiliation": "UHU", "orcid": "https://orcid.org/0000-0002-1825-0097",
    }
    assert citation["authors"][1] == {"name": "Wildlife Team"}
