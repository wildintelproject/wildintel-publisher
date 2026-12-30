"""Preparing again over the same folder publishes nothing the product no longer has."""
import zipfile
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from wildintel_publisher.entrypoints import wiring  # noqa: F401 — registers the adapters
from wildintel_publisher.modules.products.infrastructure import common


def _export(folder: Path, names: list[str]) -> None:
    common.ensure_output_dir(folder, overwrite=True)
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(name, encoding="utf-8")
    common.write_checksums(folder)


def _names(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def test_what_the_export_before_wrote_is_removed_and_nothing_else(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "there.txt").write_text("there before", encoding="utf-8")
    _export(out, ["README.md", "images/train/private.jpg", "zenodo_record.json"])
    (out / "mine.txt").write_text("added after", encoding="utf-8")
    _export(out, ["README.md"])

    common.ensure_output_dir(out, overwrite=True, source=tmp_path / "product")

    assert _names(out) == ["mine.txt", "there.txt", "zenodo_record.json"]


def test_what_a_checksums_file_with_no_list_names_is_moved_aside_not_deleted(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "data.zip").write_bytes(b"theirs")
    (out / "checksums-sha256.txt").write_text("0  data.zip\n", encoding="utf-8")

    common.ensure_output_dir(out, overwrite=True)

    assert not (out / "data.zip").exists()
    assert (tmp_path / ".out.export-set-aside" / "data.zip").read_bytes() == b"theirs"


def test_nothing_is_removed_when_the_folder_is_the_product_itself(tmp_path):
    _export(tmp_path, ["README.md"])

    common.ensure_output_dir(tmp_path, overwrite=True, source=tmp_path)

    assert (tmp_path / "README.md").is_file()


def test_a_list_that_names_a_file_outside_removes_nothing_there(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    outside = tmp_path / "keep.txt"
    outside.write_text("keep", encoding="utf-8")
    (tmp_path / ".out.export-files").write_text(f"0  ../keep.txt\n0  {outside}\n", encoding="utf-8")

    common.ensure_output_dir(out, overwrite=True)

    assert outside.is_file()


def test_a_gallery_prepared_again_loses_the_image_taken_out(tmp_path):
    gallery, out = tmp_path / "g", tmp_path / "out"
    (gallery / "images").mkdir(parents=True)
    for name in ("a.jpg", "private.jpg"):
        Image.new("RGB", (8, 8)).save(gallery / "images" / name)
    (gallery / "gallery.yaml").write_text("title: t\ndescription: d\nlicense: CC0-1.0\nversion: '1'\nauthors: [{name: A}]\n", encoding="utf-8")
    wiring.build_product_metadata().generate("image_gallery", gallery)
    zenodo = wiring.build_zenodo()
    metadata = SimpleNamespace(max_record_size_gb=50.0, max_file_size_gb=50.0, max_files=100)
    zenodo.prepare(input_dir=gallery, output_dir=out, metadata=metadata)
    (gallery / "images" / "private.jpg").unlink()

    zenodo.prepare(input_dir=gallery, output_dir=out, metadata=metadata, overwrite=True)

    [archive] = out.glob("*.zip")
    assert not [n for n in zipfile.ZipFile(archive).namelist() if "private" in n] and not list(out.rglob("private.jpg"))


def test_what_a_cut_export_left_is_removed_and_what_was_there_stays(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "mine.txt").write_text("mine", encoding="utf-8")
    common.ensure_output_dir(out, overwrite=True, source=tmp_path / "product")
    (out / "images").mkdir()
    (out / "images" / "private.jpg").write_text("x", encoding="utf-8")  # and the export is cut here

    common.ensure_output_dir(out, overwrite=True, source=tmp_path / "product")

    assert _names(out) == ["mine.txt"]


def test_nothing_is_removed_when_the_images_are_inside_the_folder(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    _export(out, ["images/a.jpg", "README.md"])

    common.ensure_output_dir(out, overwrite=True, source=tmp_path / "product", media_dir=out / "images")

    assert _names(out) == ["images/a.jpg"]


def test_a_file_that_is_not_as_the_export_wrote_it_is_moved_aside_not_deleted(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    _export(out, ["README.md"])
    (out / "README.md").write_text("rewritten by the user", encoding="utf-8")

    common.ensure_output_dir(out, overwrite=True)

    assert not (out / "README.md").exists()
    assert (tmp_path / ".out.export-set-aside" / "README.md").read_text(encoding="utf-8") == "rewritten by the user"


def test_a_copy_moved_aside_before_is_not_written_over(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    for text in ("first", "second"):
        _export(out, ["README.md"])
        (out / "README.md").write_text(text, encoding="utf-8")
    common.ensure_output_dir(out, overwrite=True)

    aside = tmp_path / ".out.export-set-aside"
    assert sorted(p.read_text(encoding="utf-8") for p in aside.iterdir()) == ["first", "second"]
