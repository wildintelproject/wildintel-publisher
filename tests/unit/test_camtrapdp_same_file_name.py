"""Cameras repeat file names across deployments: every image of the package is published."""
import csv
import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from wildintel_publisher.entrypoints import wiring  # noqa: F401 — registers the adapters
from wildintel_publisher.modules.products.domain import camtrapdp_checks
from wildintel_publisher.modules.products.infrastructure import common, product
from wildintel_publisher.shared.errors import InvalidProduct

_EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "camtrapdp" / "basic"


def _table(path):
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_two_images_with_the_same_name_are_both_published(tmp_path):
    package = shutil.copytree(_EXAMPLE, tmp_path / "package")
    (package / "metadata.json").unlink(missing_ok=True)
    rows = _table(package / "media.csv")
    for row, folder, colour in ((rows[0], "one", "red"), (rows[1], "two", "blue")):
        (package / "images" / folder).mkdir()
        Image.new("RGB", (8, 8), colour).save(package / "images" / folder / "IMG_0001.jpg")
        row["filePath"], row["fileName"] = f"images/{folder}/IMG_0001.jpg", "IMG_0001.jpg"
    common.write_csv(package / "media.csv", list(rows[0]), rows)
    (tmp_path / "out").mkdir()

    product.get_adapter(product.CAMTRAPDP).prepare(package, tmp_path / "out", mirror=True, image_timeout=1)

    names = [row["fileName"] for row in _table(tmp_path / "out" / "media.csv")[:2]]
    assert names[0] == "IMG_0001.jpg" and names[1] != names[0]
    reds = []
    for name in names:
        [found] = (tmp_path / "out" / "images").rglob(name)
        reds.append(Image.open(found).convert("RGB").getpixel((4, 4))[0])
    assert reds[0] > 200 and reds[1] < 60


def test_rows_of_one_same_file_keep_their_name(tmp_path):
    common.write_csv(tmp_path / "media.csv", ["mediaID", "fileName", "filePath"], [
        {"mediaID": "a", "fileName": "x.jpg", "filePath": "images/x.jpg"},
        {"mediaID": "b", "fileName": "x.jpg", "filePath": "images/x.jpg"},
    ])

    assert common.make_file_names_distinct(tmp_path) == 0


def test_with_every_media_private_their_observations_go_too(tmp_path):
    package = shutil.copytree(_EXAMPLE, tmp_path / "package")
    rows = _table(package / "media.csv")
    for row in rows:
        row["filePublic"] = "false"
    common.write_csv(package / "media.csv", list(rows[0]), rows)

    common.drop_observations_of_removed_media(package, common.keep_only_public_media(package))

    assert not [row for row in _table(package / "observations.csv") if row["mediaID"]]


def test_a_token_in_an_address_of_the_datapackage_is_refused(tmp_path):
    package = shutil.copytree(_EXAMPLE, tmp_path / "package")
    path = package / "datapackage.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["homepage"] = "https://user:secret@example.org/x"
    path.write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "out").mkdir()

    with pytest.raises(InvalidProduct, match="datapackage.json has an address with a user or a token"):
        product.get_adapter(product.CAMTRAPDP).prepare(package, tmp_path / "out", mirror=True, image_timeout=1)


@pytest.mark.parametrize("query", ["rt=abc", "access_token=abc", "X-Goog-Signature=abc"])
def test_an_address_with_a_token_is_told(query):
    assert camtrapdp_checks.signed(f"https://trapper.example/media/a.jpg?{query}")


def test_an_address_with_a_user_and_a_password_is_told():
    assert camtrapdp_checks.signed("https://alice:secret@example.org/a.jpg")
    assert not camtrapdp_checks.signed("https://example.org/@alice/a.jpg")
