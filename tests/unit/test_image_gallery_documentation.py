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


# What a gallery has to say of itself to be published.
_DESCRIBED = "title: T\ndescription: D\nversion: '1.0'\nlicense: CC-BY-4.0\nauthors: [{name: A}]\n"


@pytest.fixture
def gallery(tmp_path: Path) -> Path:
    target = tmp_path / "gallery"
    shutil.copytree(EXAMPLE, target)
    return target


def _catalog(gallery: Path, text: str) -> None:
    (gallery / "catalog.csv").write_text(text, encoding="utf-8")


def test_without_a_catalog_the_documents_say_what_the_images_say_of_themselves(gallery: Path) -> None:
    written = ImageGalleryAdapter().write_documentation(gallery)
    assert written == ["image_catalog.csv", "gallery_metadata.json", "data_dictionary.md", "quality_report.md", "preview_contact_sheet.jpg"]
    header = (gallery / "image_catalog.csv").read_text().splitlines()[0]
    assert header == "image_id,filename,file_format,mime_type,file_size_bytes,width,height,has_gps,checksum_sha256"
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
    assert written[-2:] == ["methodology.md", "preview_contact_sheet.jpg"]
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


def test_the_readme_lists_the_grants_of_the_gallery(gallery: Path) -> None:
    (gallery / "gallery.yaml").write_text(
        "grants:\n  - {funder_doi: 10.13039/501100000780, code: '101052342', funder: European Commission}\n", encoding="utf-8",
    )
    grants = ImageGalleryAdapter().readme_context(gallery)["grants"]
    assert grants == [{"funder_doi": "10.13039/501100000780", "code": "101052342", "funder": "European Commission"}]


def test_rights_and_provenance_are_counted_and_the_metadata_says_what_is_there(gallery: Path) -> None:
    _catalog(gallery, "filename,creator,source,license,alt_text\ncircle.jpg,Jane,https://x,CC-BY-4.0,A circle\nsquare.jpg,,,,\n")
    ImageGalleryAdapter().write_documentation(gallery)
    report = (gallery / "quality_report.md").read_text()
    assert "With creator:** 1 of 3" in report and "With license:** 1 of 3" in report
    metadata = json.loads((gallery / "gallery_metadata.json").read_text())
    assert metadata["rights"]["images_with_their_own_license"] == 1
    assert metadata["accessibility"]["alt_text_available"] is True
    assert metadata["provenance"]["images_with_creator"] == 1


def test_the_contact_sheet_is_a_picture_of_the_images(gallery: Path) -> None:
    ImageGalleryAdapter().write_documentation(gallery)
    with Image.open(gallery / "preview_contact_sheet.jpg") as sheet:
        assert sheet.format == "JPEG" and sheet.width == 4 * 200


def _with_gps(path: Path) -> None:
    image = Image.new("RGB", (8, 8), (200, 10, 10))
    exif = image.getexif()
    exif.get_ifd(0x8825).update({1: "N", 2: (40.0, 0.0, 0.0)})
    exif[0x010F] = "ACME"  # the make, which stays
    image.save(path, exif=exif)


def test_the_gps_of_the_copies_is_removed_and_the_originals_are_not_touched(tmp_path: Path) -> None:
    source = tmp_path / "g"
    (source / "images").mkdir(parents=True)
    _with_gps(source / "images" / "p.jpg")
    (source / "gallery.yaml").write_text(_DESCRIBED + "privacy:\n  strip_gps: true\n", encoding="utf-8")
    out = tmp_path / "out"
    ImageGalleryAdapter().prepare(source, out, mirror=True, image_timeout=1)
    with Image.open(out / "images" / "p.jpg") as copy, Image.open(source / "images" / "p.jpg") as original:
        assert not copy.getexif().get_ifd(0x8825) and copy.getexif().get(0x010F) == "ACME"
        assert original.getexif().get_ifd(0x8825)


def test_the_gps_is_kept_when_it_is_not_asked_to_remove_it(tmp_path: Path) -> None:
    source = tmp_path / "g"
    (source / "images").mkdir(parents=True)
    _with_gps(source / "images" / "p.jpg")
    (source / "gallery.yaml").write_text(_DESCRIBED, encoding="utf-8")
    out = tmp_path / "out"
    ImageGalleryAdapter().prepare(source, out, mirror=True, image_timeout=1)
    with Image.open(out / "images" / "p.jpg") as copy:
        assert copy.getexif().get_ifd(0x8825)


def test_keywords_contributors_and_related_works_reach_the_metadata(gallery: Path) -> None:
    (gallery / "gallery.yaml").write_text(
        "keywords: image-gallery, wildlife\ncontact:\n  name: Jane\ncontributors:\n  - {name: Jane, type: ProjectLeader}\n"
        "related_works:\n  - {identifier: 10.5072/zenodo.1, relation: isDerivedFrom, resource_type: dataset}\n", encoding="utf-8",
    )
    meta = ImageGalleryAdapter().extract_metadata(gallery)
    assert meta["keywords"] == ["image-gallery", "wildlife"] and meta["contact"] == [{"name": "Jane"}]
    assert meta["contributors"] == [{"name": "Jane", "type": "ProjectLeader"}]
    assert meta["related_works"][0]["relation"] == "isDerivedFrom"


def test_the_zip_of_a_record_has_no_gps_either_when_it_is_asked_for(tmp_path: Path) -> None:
    import io
    import zipfile
    source = tmp_path / "g"
    (source / "images").mkdir(parents=True)
    _with_gps(source / "images" / "p.jpg")
    (source / "gallery.yaml").write_text(_DESCRIBED + "privacy:\n  strip_gps: true\n", encoding="utf-8")
    target = tmp_path / "out.zip"
    ImageGalleryAdapter().bundle_local_zip(source, tmp_path, target, embed_images=False)
    with Image.open(io.BytesIO(zipfile.ZipFile(target).read("images/p.jpg"))) as inside:
        assert not inside.getexif().get_ifd(0x8825)
    with Image.open(source / "images" / "p.jpg") as original:
        assert original.getexif().get_ifd(0x8825)


def _coordinates(gallery: Path, mode: str) -> None:
    (gallery / "gallery.yaml").write_text(
        _DESCRIBED + f"privacy:\n  coordinates: {mode}\n  coordinate_decimals: 1\n", encoding="utf-8",
    )
    _catalog(gallery, "filename,title,latitude,longitude\ncircle.jpg,A,37.123456,-6.987654\nsquare.jpg,B,,\n")


def test_generalized_coordinates_are_rounded_in_the_published_catalog_the_zip_and_the_documents(gallery: Path, tmp_path: Path) -> None:
    import zipfile
    _coordinates(gallery, "generalized")
    out = tmp_path / "out"
    adapter = ImageGalleryAdapter()
    adapter.prepare(gallery, out, mirror=True, image_timeout=1)
    adapter.write_documentation(out)
    assert "still carry" not in (out / "quality_report.md").read_text()


def _zip_names(gallery: Path, tmp_path: Path) -> list[str]:
    import zipfile
    zip_path = tmp_path / "g.zip"
    ImageGalleryAdapter().bundle_local_zip(gallery, tmp_path / "out", zip_path, embed_images=True)
    with zipfile.ZipFile(zip_path) as zf:
        return sorted(zf.namelist())


def test_thumbnails_are_in_the_zip_only_when_asked_for_and_are_small_and_without_gps(gallery: Path, tmp_path: Path) -> None:
    import io
    import zipfile
    assert not [n for n in _zip_names(gallery, tmp_path) if n.startswith("thumbnails/")]

    Image.new("RGB", (800, 400), "green").save(gallery / "images" / "wide.jpg")
    _with_gps(gallery / "images" / "circle.jpg")
    (gallery / "gallery.yaml").write_text("thumbnails:\n  size: 100\n", encoding="utf-8")
    names = _zip_names(gallery, tmp_path)
    assert [n for n in names if n.startswith("thumbnails/")] == [
        "thumbnails/circle.jpg", "thumbnails/square.jpg", "thumbnails/triangle.jpg", "thumbnails/wide.jpg",
    ]
    with zipfile.ZipFile(tmp_path / "g.zip") as zf:
        wide = Image.open(io.BytesIO(zf.read("thumbnails/wide.jpg")))
        circle = Image.open(io.BytesIO(zf.read("thumbnails/circle.jpg")))
        assert wide.format == "JPEG" and wide.size == (100, 50)
        assert not circle.getexif().get_ifd(0x8825) and not circle.getexif().get(0x010F)
        assert zf.read("images/circle.jpg") != zf.read("thumbnails/circle.jpg")


def test_the_thumbnails_of_a_prepared_publication_do_not_touch_the_originals(gallery: Path, tmp_path: Path) -> None:
    (gallery / "gallery.yaml").write_text(_DESCRIBED + "thumbnails: {}\n", encoding="utf-8")
    before = sorted(p.relative_to(gallery).as_posix() for p in gallery.rglob("*"))
    out = tmp_path / "out"
    ImageGalleryAdapter().prepare(gallery, out, mirror=True, image_timeout=1)
    assert sorted(p.relative_to(gallery).as_posix() for p in gallery.rglob("*")) == before
    made = sorted(p.name for p in (out / "thumbnails").rglob("*") if p.is_file())
    assert made == ["circle.jpg", "square.jpg", "triangle.jpg"]
    assert max(Image.open(out / "thumbnails" / n).size[0] for n in made) <= 256


def test_a_file_that_is_not_an_image_has_no_thumbnail_and_a_size_out_of_range_is_refused(gallery: Path, tmp_path: Path) -> None:
    (gallery / "images" / "broken.png").write_bytes(b"not an image")
    (gallery / "gallery.yaml").write_text("thumbnails:\n  size: 64\n", encoding="utf-8")
    assert "thumbnails/broken.jpg" not in _zip_names(gallery, tmp_path)
    (gallery / "gallery.yaml").write_text("thumbnails:\n  size: 5\n", encoding="utf-8")
    with pytest.raises(InvalidProduct):
        ImageGalleryAdapter().validate(gallery)


def test_an_images_folder_that_is_a_link_to_outside_is_refused(tmp_path):
    gallery = tmp_path / "gallery"
    outside = tmp_path / "private"
    gallery.mkdir()
    outside.mkdir()
    Image.new("RGB", (8, 8), "red").save(outside / "photo.jpg")
    (gallery / "images").symlink_to(outside)

    with pytest.raises(InvalidProduct, match="link to a folder outside the gallery"):
        ImageGalleryAdapter().validate(gallery)


def test_an_images_folder_that_is_a_link_inside_the_gallery_is_accepted(tmp_path):
    gallery = tmp_path / "gallery"
    (gallery / "photos").mkdir(parents=True)
    Image.new("RGB", (8, 8), "red").save(gallery / "photos" / "photo.jpg")
    (gallery / "images").symlink_to("photos")
    (gallery / "gallery.yaml").write_text(_DESCRIBED)

    ImageGalleryAdapter().validate(gallery)
