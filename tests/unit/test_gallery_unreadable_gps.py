"""With the coordinates omitted, an image that cannot be read is not published: it may say the exact place."""
import pytest
from PIL import Image

from wildintel_publisher.entrypoints import wiring  # noqa: F401 — registers the adapters
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.shared.errors import InvalidProduct

_CARD = "title: t\ndescription: d\nlicense: CC0-1.0\nversion: '1'\nauthors: [{name: A}]\n"


def _gallery(root, extra):
    (root / "images").mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(root / "images" / "ok.jpg")
    (root / "images" / "broken.jpg").write_bytes(b"\xff\xd8\xffbroken")
    (root / "gallery.yaml").write_text(_CARD + extra, encoding="utf-8")
    return root


@pytest.mark.parametrize("policy", ["omitted", "generalized"])
def test_an_image_that_cannot_be_read_stops_the_publication(policy, tmp_path):
    source = _gallery(tmp_path / "g", f"privacy: {{coordinates: {policy}}}\n")
    (tmp_path / "out").mkdir()

    with pytest.raises(InvalidProduct, match="cannot be read"):
        product.get_adapter(product.IMAGE_GALLERY).prepare(source, tmp_path / "out", mirror=True, image_timeout=1)


def test_it_is_published_when_nothing_is_said_of_coordinates(tmp_path):
    source = _gallery(tmp_path / "g", "")
    (tmp_path / "out").mkdir()

    product.get_adapter(product.IMAGE_GALLERY).prepare(source, tmp_path / "out", mirror=True, image_timeout=1)
