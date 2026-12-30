"""A description file with a token in an address is refused: it would be published."""
import pytest
from PIL import Image

from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import AIModelAdapter
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import YoloAdapter
from wildintel_publisher.shared.errors import InvalidProduct

_URL = "homepage: https://user:secret@github.com/o/r\n"


def test_a_model_with_a_token_in_an_address_is_refused(tmp_path):
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "best.pt").write_bytes(b"w")
    (tmp_path / "model.yaml").write_text("title: T\ncode_url: https://user:secret@github.com/o/r\n")

    with pytest.raises(InvalidProduct, match="model.yaml has an address with a user or a token"):
        AIModelAdapter().validate(tmp_path)


@pytest.mark.parametrize("name", ["gallery.yaml", "catalog.csv"])
def test_a_gallery_with_a_token_in_an_address_is_refused(tmp_path, name):
    Image.new("RGB", (8, 8), "red").save(tmp_path / "photo.jpg")
    (tmp_path / "gallery.yaml").write_text("title: T\n")
    (tmp_path / name).write_text(_URL if name.endswith("yaml") else "filename,source\nphoto.jpg,https://u:p@host/a\n")

    with pytest.raises(InvalidProduct, match=f"{name} has an address with a user or a token"):
        ImageGalleryAdapter().validate(tmp_path)


def test_a_dataset_with_a_token_in_an_address_is_refused(tmp_path):
    for split in ("train", "val"):
        (tmp_path / "images" / split).mkdir(parents=True)
        Image.new("RGB", (8, 8), "red").save(tmp_path / "images" / split / "a.jpg")
    (tmp_path / "data.yaml").write_text("train: images/train\nval: images/val\nnames: [a]\n" + _URL)

    with pytest.raises(InvalidProduct, match="data.yaml has an address with a user or a token"):
        YoloAdapter().validate(tmp_path)
