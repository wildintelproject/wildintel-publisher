"""With the coordinates anonymised, no published image says the exact place."""
import shutil
from pathlib import Path

import pytest
from PIL import Image

from wildintel_publisher.entrypoints import wiring  # noqa: F401 — registers the adapters
from wildintel_publisher.modules.products.infrastructure import product

_EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "camtrapdp" / "basic"


@pytest.mark.parametrize("decimals", [1, 6])  # 6: the table already has less, so nothing is rounded
def test_images_of_an_anonymised_package_carry_no_position(tmp_path, decimals):
    package = shutil.copytree(_EXAMPLE, tmp_path / "package")
    (package / "metadata.json").unlink(missing_ok=True)
    first = sorted((package / "images").iterdir())[0]
    with Image.open(first) as image:
        exif = image.getexif()
        exif[0x8825] = {1: "N", 2: (37.0, 1.0, 2.0)}
        image.load()
        image.save(first, exif=exif)
    adapter = product.get_adapter(product.CAMTRAPDP)
    adapter.anonymize_coordinates(package, decimals=decimals)
    (tmp_path / "out").mkdir()

    adapter.prepare(package, tmp_path / "out", mirror=True, image_timeout=1)

    published = list((tmp_path / "out" / "images").rglob("*.jpg"))
    assert published
    for path in published:
        with Image.open(path) as image:
            assert not image.getexif().get_ifd(0x8825)
    with Image.open(first) as image:
        assert image.getexif().get_ifd(0x8825)  # the source is not changed
