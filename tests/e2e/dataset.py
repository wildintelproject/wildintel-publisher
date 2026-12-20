"""A tiny YOLO dataset, different on each run, and its second revision."""
from __future__ import annotations

import hashlib
import os
import zipfile
from pathlib import Path

import yaml
from PIL import Image

SPLITS = ("train", "val", "test")
# What must never reach a repository.
PRIVATE = (".env", "__MACOSX/junk", "images/train/.DS_Store")


def _image(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.frombytes("RGB", (32, 32), os.urandom(32 * 32 * 3)).save(path)


def _label(path: Path, klass: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{klass} 0.5 0.5 0.25 0.25\n", encoding="utf-8")


def _add(root: Path, split: str, name: str, klass: int) -> None:
    _image(root / "images" / split / f"{name}.png")
    _label(root / "labels" / split / f"{name}.txt", klass)


def _write_yaml(root: Path, version: str) -> None:
    data = {
        "train": "images/train", "val": "images/val", "test": "images/test", "nc": 2, "names": ["fox", "deer"],
        "title": "wildintel-publisher end-to-end test (made-up data)",
        "description": "Random noise images made by an automatic test. Not a real dataset.",
        "version": version, "license": "CC-BY-4.0",
        "authors": [{"name": "Test Author", "affiliation": "Test"}],
    }
    (root / "data.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


def create(root: Path) -> Path:
    """Version 1.0: two images per split, a subfolder, an extra file and some private ones."""
    for split in SPLITS:
        _add(root, split, "a", 0)
        _add(root, split, "b", 1)
    _add(root, "train", "site-1/c", 0)
    (root / "notes").mkdir()
    (root / "notes" / "README.txt").write_text("Sent along by the authors.\n", encoding="utf-8")
    for private in PRIVATE:
        (root / private).parent.mkdir(parents=True, exist_ok=True)
        (root / private).write_text("private\n", encoding="utf-8")
    _write_yaml(root, "1.0")
    return root


def revise(root: Path) -> None:
    """Version 1.1: an image added, a label corrected and an image removed with its label."""
    _add(root, "train", "d", 1)
    _label(root / "labels" / "val" / "a.txt", 1)
    (root / "images" / "train" / "b.png").unlink()
    (root / "labels" / "train" / "b.txt").unlink()
    _write_yaml(root, "1.1")


def zipped(root: Path, archive: Path) -> Path:
    with zipfile.ZipFile(archive, "w") as out:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                out.write(path, path.relative_to(root).as_posix())
    return archive


def fingerprint(root: Path, *folders: str) -> dict[str, str]:
    """The sha256 of each file under some folders, hidden ones left out."""
    found = {}
    for folder in folders:
        for path in sorted((root / folder).rglob("*")):
            relative = path.relative_to(root)
            if path.is_file() and not any(part.startswith(".") for part in relative.parts):
                found[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found
