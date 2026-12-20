"""What a downloaded publication must be. It does not trust the app: it reads the files."""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from wildintel_publisher.modules.products.infrastructure import yolo_adapter

from . import dataset

# Added for the viewer of Hugging Face Hub, beside the images.
VIEWER_FILE = "metadata.jsonl"


def unpacked(download: Path, work: Path) -> Path:
    """The dataset as someone who downloads it gets it: a record holds it in yolo.zip, the Hub loose."""
    archive = download / "yolo.zip"
    if not archive.is_file():
        return download
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(work)
    return work


def same_dataset(published: Path, source: Path) -> None:
    """The images, labels and extras published are those of the source, and nothing else."""
    names = [p.relative_to(published).as_posix() for p in published.rglob("*") if p.is_file()]
    private = [n for n in names if n.endswith((".env", ".DS_Store")) or "__MACOSX" in n]
    assert not private, f"private files published: {private}"
    got = {n: h for n, h in dataset.fingerprint(published, "images", "labels").items() if not n.endswith(VIEWER_FILE)}
    assert got == dataset.fingerprint(source, "images", "labels")
    notes = list(published.rglob("notes/README.txt"))
    assert len(notes) == 1 and notes[0].read_bytes() == (source / "notes" / "README.txt").read_bytes()
    yolo_adapter.check_dataset(published)  # it can still be trained with


def checksums_hold(download: Path) -> None:
    """Every file checksums-sha256.txt names is there, with that content."""
    listing = download / "checksums-sha256.txt"
    assert listing.is_file(), "no checksums published"
    for line in listing.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            digest, name = line.split(maxsplit=1)
            assert hashlib.sha256((download / name).read_bytes()).hexdigest() == digest, name


def cites(download: Path, identifiers: list[str]) -> None:
    """CITATION.cff names the identifiers the other repositories gave."""
    citation = (download / "CITATION.cff").read_text(encoding="utf-8")
    missing = [i for i in identifiers if i not in citation]
    assert not missing, f"CITATION.cff lacks {missing}"
