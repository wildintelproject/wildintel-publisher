"""The documents of an image gallery: the catalog of the authors, what is computed from the images and what is written."""
import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from wildintel_publisher.modules.products.infrastructure import image_gallery_documentation as documentation
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter
from wildintel_publisher.shared.errors import InvalidProduct

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "image_gallery" / "described"


@pytest.fixture
def gallery(tmp_path: Path) -> Path:
    target = tmp_path / "gallery"
    shutil.copytree(EXAMPLE, target)
    return target


def _catalog(gallery: Path, text: str) -> None:
    (gallery / "catalog.csv").write_text(text, encoding="utf-8")


def test_without_a_catalog_the_documents_say_what_the_images_say_of_themselves(gallery: Path) -> None:
    written = ImageGalleryAdapter().write_documentation(gallery)
    assert written == ["image_catalog.csv", "gallery_metadata.json", "data_dictionary.md", "quality_report.md"]
    header = (gallery / "image_catalog.csv").read_text().splitlines()[0]
    assert header == "image_id,filename,file_format,file_size_bytes,width,height,has_gps,checksum_sha256"
    assert not (gallery / "methodology.md").exists()
    assert "Catalog" not in (gallery / "quality_report.md").read_text()


def test_the_catalog_of_the_authors_adds_its_columns_and_matches_by_name(gallery: Path) -> None:
    _catalog(gallery, "filename,title,species,tags\ncircle.jpg,A circle,Red fox,night;wet\n")
    ImageGalleryAdapter().write_documentation(gallery, "documentation")
    lines = (gallery / "documentation" / "image_catalog.csv").read_text().splitlines()
    assert lines[0].split(",")[-4:] == ["title", "species", "tags", "checksum_sha256"]
    circle = next(line for line in lines if "circle.jpg" in line)
    assert "A circle,Red fox,night;wet" in circle
    assert "Images with a row in catalog.csv:** 1 of 3" in (gallery / "documentation" / "quality_report.md").read_text()


def test_a_row_that_matches_no_image_is_in_the_report(gallery: Path) -> None:
    _catalog(gallery, "filename,title\nghost.jpg,Nothing\n")
    ImageGalleryAdapter().write_documentation(gallery)
    assert "match no image: ghost.jpg" in (gallery / "quality_report.md").read_text()


@pytest.mark.parametrize("text, problem", [
    ("title\nA\n", "needs a `filename` column"),
    ("filename,colour\na.jpg,red\n", "not known: colour"),
    ("filename,captured_at\na.jpg,14/10/2026\n", "not ISO 8601"),
    ("filename,latitude\na.jpg,95\n", "between -90 and 90"),
    ("filename\na.jpg\na.jpg\n", "is twice"),
])
def test_a_catalog_that_is_not_valid_is_refused_with_what_is_wrong(gallery: Path, text: str, problem: str) -> None:
    _catalog(gallery, text)
    with pytest.raises(InvalidProduct, match=problem):
        ImageGalleryAdapter().validate(gallery)


def test_identical_files_and_unreadable_files_are_reported(gallery: Path) -> None:
    shutil.copy(gallery / "images" / "circle.jpg", gallery / "images" / "copy.jpg")
    (gallery / "images" / "broken.png").write_bytes(b"not an image")
    ImageGalleryAdapter().write_documentation(gallery)
    report = (gallery / "quality_report.md").read_text()
    assert "1 group(s) of identical files" in report
    assert "broken.png" in report.split("cannot be read as images")[1]


def test_gps_in_the_exif_is_flagged_in_the_catalog_and_the_report(tmp_path: Path) -> None:
    folder = tmp_path / "g"
    (folder / "images").mkdir(parents=True)
    image = Image.new("RGB", (8, 8))
    exif = image.getexif()
    exif.get_ifd(0x8825).update({1: "N", 2: (40.0, 0.0, 0.0)})
    image.save(folder / "images" / "p.jpg", exif=exif)
    ImageGalleryAdapter().write_documentation(folder)
    assert ",true," in (folder / "image_catalog.csv").read_text()
    assert "1 of 1" in (folder / "quality_report.md").read_text()


def test_methodology_is_only_written_when_the_card_has_something_for_it(gallery: Path) -> None:
    (gallery / "gallery.yaml").write_text(
        (gallery / "gallery.yaml").read_text()
        + "acquisition:\n  method: Camera trapping\n  period_start: '2026-01-01'\nprivacy:\n  coordinates: generalized\n"
        "ethics: No people appear.\n", encoding="utf-8",
    )
    written = ImageGalleryAdapter().write_documentation(gallery)
    assert written[-1] == "methodology.md"
    text = (gallery / "methodology.md").read_text()
    assert "Camera trapping" in text and "generalized" in text and "No people appear." in text
    metadata = json.loads((gallery / "gallery_metadata.json").read_text())
    assert metadata["privacy"] == {"coordinates": "generalized"}
    assert metadata["acquisition"]["method"] == "Camera trapping"


def test_the_end_of_the_period_does_not_come_before_its_start(gallery: Path) -> None:
    (gallery / "gallery.yaml").write_text(
        "acquisition:\n  period_start: '2026-05-01'\n  period_end: '2026-01-01'\n", encoding="utf-8",
    )
    with pytest.raises(InvalidProduct):
        ImageGalleryAdapter().validate(gallery)


def test_the_catalog_goes_in_the_zip_of_a_record(gallery: Path, tmp_path: Path) -> None:
    import zipfile
    _catalog(gallery, "filename,title\ncircle.jpg,A circle\n")
    target = tmp_path / "out.zip"
    ImageGalleryAdapter().bundle_local_zip(gallery, tmp_path, target, embed_images=False)
    assert "catalog.csv" in zipfile.ZipFile(target).namelist()


def test_the_readme_lists_the_documents(gallery: Path) -> None:
    context = ImageGalleryAdapter().readme_context(gallery)
    assert context["documentation_files"][:2] == ["image_catalog.csv", "gallery_metadata.json"]
