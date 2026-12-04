"""A zip is only extracted if what it holds fits on the disk."""
import shutil
import zipfile
from collections import namedtuple

import pytest

from wildintel_publisher.shared import archives
from wildintel_publisher.shared.errors import NotEnoughSpace

Usage = namedtuple("Usage", "total used free")


def _zip(tmp_path):
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("big.csv", "0" * 10_000)
    return path


@pytest.mark.parametrize("free, fits", [(10_000, True), (9_999, False)])
def test_what_counts_is_what_it_holds_not_what_it_weighs(tmp_path, monkeypatch, free, fits):
    monkeypatch.setattr(shutil, "disk_usage", lambda path: Usage(0, 0, free))
    out = tmp_path / "out"
    out.mkdir()

    with zipfile.ZipFile(_zip(tmp_path)) as zf:
        if fits:
            archives.extract_all(zf, out)
        else:
            with pytest.raises(NotEnoughSpace):
                archives.extract_all(zf, out)

    assert (out / "big.csv").exists() is fits
