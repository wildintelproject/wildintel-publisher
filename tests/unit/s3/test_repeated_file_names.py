"""Cameras repeat file names: each image goes to the bucket."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from wildintel_publisher.entrypoints import wiring

_TABLE = "mediaID,fileName,filePath,filePublic\nm1,IMG_0001.jpg,one/IMG_0001.jpg,true\nm2,IMG_0001.jpg,two/IMG_0001.jpg,true\n"


def _package(root: Path) -> Path:
    for folder in ("one", "two"):
        (root / folder).mkdir(parents=True)
        (root / folder / "IMG_0001.jpg").write_bytes(folder.encode())
    (root / "media.csv").write_text(_TABLE, encoding="utf-8")
    return root


def _upload(root: Path, **options):
    with patch("wildintel_publisher.modules.s3.infrastructure.boto_store.boto3.client", return_value=MagicMock()):
        return wiring.build_s3().run_upload(
            input_dir=root, bucket="b", access_key="k", secret_key="s", public_base_url="https://public.test", **options,
        )


def test_two_images_with_the_same_name_are_both_uploaded(tmp_path):
    root = _package(tmp_path / "p")

    result = _upload(root)

    addresses = [line.split(",")[2] for line in (root / "media.csv").read_text(encoding="utf-8").splitlines()[1:]]
    assert result["uploaded"] == 2 and len(set(addresses)) == 2


def test_a_dry_run_leaves_media_csv_as_it_was(tmp_path):
    root = _package(tmp_path / "p")

    result = _upload(root, dry_run=True)

    assert result["downloaded_images"] == 2
    assert (root / "media.csv").read_text(encoding="utf-8") == _TABLE


def test_an_upload_that_fails_leaves_media_csv_as_it_was(tmp_path):
    root = _package(tmp_path / "p")
    store = MagicMock()
    store.upload_file.side_effect = RuntimeError("refused")
    store.head_object.side_effect = RuntimeError("refused")

    with patch("wildintel_publisher.modules.s3.infrastructure.boto_store.boto3.client", return_value=store), pytest.raises(Exception):
        wiring.build_s3().run_upload(input_dir=root, bucket="b", access_key="k", secret_key="s", public_base_url="https://public.test")

    assert (root / "media.csv").read_text(encoding="utf-8") == _TABLE
