"""A version is read as written, and a license has to be an identifier."""
import pytest

from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import read_model_card
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import GalleryCard, read_gallery_card
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import _data_yaml_path, _load_data_yaml


@pytest.mark.parametrize("read,name", [(read_model_card, "model.yaml"), (read_gallery_card, "gallery.yaml")])
def test_a_card_keeps_its_version_as_written(tmp_path, read, name):
    (tmp_path / name).write_text("version: 1.10\n", encoding="utf-8")

    assert read(tmp_path).version == "1.10"


def test_data_yaml_keeps_its_version_as_written(tmp_path):
    _data_yaml_path(tmp_path).write_text("version: 1.10\nnames: [a]\n", encoding="utf-8")

    assert _load_data_yaml(tmp_path)["version"] == "1.10"


def test_a_gallery_license_has_to_be_an_identifier():
    with pytest.raises(ValueError, match="SPDX"):
        GalleryCard.model_validate({"license": "Apache 2.0"})


def test_a_gallery_that_says_nothing_of_itself_is_not_prepared(tmp_path):
    from PIL import Image

    from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter
    from wildintel_publisher.shared.errors import InvalidProduct

    (tmp_path / "g" / "images").mkdir(parents=True)
    (tmp_path / "g" / "gallery.yaml").write_text("title: T\n", encoding="utf-8")
    Image.new("RGB", (8, 8)).save(tmp_path / "g" / "images" / "a.jpg")

    with pytest.raises(InvalidProduct, match="description, license, authors"):
        ImageGalleryAdapter().prepare(tmp_path / "g", tmp_path / "out", mirror=True, image_timeout=1)


def test_the_thumbnails_of_a_zip_are_not_counted_as_images(tmp_path):
    import zipfile

    from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter

    with zipfile.ZipFile(tmp_path / "g.zip", "w") as zf:
        zf.writestr("images/a.jpg", b"")
        zf.writestr("thumbnails/a.jpg", b"")

    assert ImageGalleryAdapter().readme_context(tmp_path)["image_count"] == 1


def test_a_catalog_row_with_too_many_fields_is_told(tmp_path):
    from wildintel_publisher.modules.products.infrastructure.image_gallery_documentation import read_catalog
    from wildintel_publisher.shared.errors import InvalidProduct

    (tmp_path / "catalog.csv").write_text("filename,title\na.jpg,one,two\n", encoding="utf-8")

    with pytest.raises(InvalidProduct, match="row 2 has more fields"):
        read_catalog(tmp_path / "catalog.csv")


def test_the_catalog_follows_the_images_spread_for_the_hub(tmp_path):
    from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import gallery_images, shard_large_folders
    from wildintel_publisher.modules.products.infrastructure.image_gallery_documentation import match_rows, read_catalog

    (tmp_path / "images" / "day").mkdir(parents=True)
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (tmp_path / "images" / "day" / name).write_bytes(b"x")
    (tmp_path / "catalog.csv").write_text("filename,title\nday/a.jpg,A\nb.jpg,B\n", encoding="utf-8")

    shard_large_folders(tmp_path, max_files=2)

    relative = [p.relative_to(tmp_path / "images").as_posix() for p in gallery_images(tmp_path)]
    matched, lost = match_rows(read_catalog(tmp_path / "catalog.csv"), relative)
    assert not lost and sorted(row["title"] for row in matched.values()) == ["A", "B"]
    assert all(row["filename"] == name for name, row in matched.items())
