"""ModelFolders on disk (see ai_model_adapter)."""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import yaml

from wildintel_publisher.modules.products.domain.ports import ModelFolders
from wildintel_publisher.modules.products.infrastructure import yolo_archives
from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import (
    ADDITIONAL_INFO_DIRNAME,
    MODEL_YAML_FILENAME,
    WEIGHTS_DIRNAME,
    is_hidden,
    read_model_card,
    refuse_links_out,
)
from wildintel_publisher.shared.errors import InvalidProduct


def model_folder(extracted: Path) -> Path:
    """The folder of the model inside an extracted zip: its root, or the only folder it holds.

    Args:
        extracted: Where the zip was extracted.

    Returns:
        The folder with ``weights/``.

    Raises:
        InvalidProduct: there is no ``weights/`` in either place.
    """
    if (extracted / WEIGHTS_DIRNAME).is_dir():
        return extracted
    folders = [p for p in extracted.iterdir() if p.is_dir() and p.name != "__MACOSX" and not p.name.startswith(".")]
    if len(folders) == 1 and (folders[0] / WEIGHTS_DIRNAME).is_dir():
        return folders[0]
    raise InvalidProduct(f"The zip has no {WEIGHTS_DIRNAME}/ at its root, nor inside a single folder.")


def _link(source: str, target: str) -> None:
    """Links a file into a folder just made, or copies it where a link can't be made, as to another disk.

    Args:
        source: The file.
        target: Where, with nothing there yet.
    """
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


class DiskModelFolders(ModelFolders):
    """``ModelFolders`` on disk."""

    def extract_source(self, source: str, target: Path) -> Path:
        """See ``ModelFolders.extract_source``."""
        return yolo_archives.extract_source(source, target, find=model_folder)

    def create_working_copy(self, source: Path, target: Path) -> Path:
        """See ``ModelFolders.create_working_copy``."""
        if not source.is_dir():
            raise InvalidProduct(f"{source} does not exist or is not a folder.")
        refuse_links_out(source)
        if not self.weights(source):
            raise InvalidProduct(f"{source} has no files in {WEIGHTS_DIRNAME}/, where the weights of the model go.")
        if (source / MODEL_YAML_FILENAME).is_file():
            read_model_card(source)  # says what is wrong with it before anything is made
        shutil.rmtree(target, ignore_errors=True)  # only links and copies of an earlier attempt
        target.mkdir(parents=True)
        # A copy, as the editor writes it; the files, which nothing writes, are linked.
        if (source / MODEL_YAML_FILENAME).is_file():
            shutil.copyfile(source / MODEL_YAML_FILENAME, target / MODEL_YAML_FILENAME)
        else:
            (target / MODEL_YAML_FILENAME).write_text("{}\n", encoding="utf-8")
        for name in (WEIGHTS_DIRNAME, ADDITIONAL_INFO_DIRNAME):
            if (source / name).is_dir():
                shutil.copytree(
                    source / name, target / name, copy_function=_link,
                    ignore=shutil.ignore_patterns(".*", "__MACOSX"),
                )
        return target

    def read_card(self, directory: Path) -> dict[str, Any]:
        """See ``ModelFolders.read_card``."""
        return read_model_card(directory).model_dump()

    def write_card(self, directory: Path, card: Any) -> None:
        """See ``ModelFolders.write_card``."""
        kept = {key: value for key, value in card.model_dump(exclude_none=True).items() if value not in ("", [], {})}
        (directory / MODEL_YAML_FILENAME).write_text(
            yaml.safe_dump(kept, sort_keys=False, allow_unicode=True), encoding="utf-8",
        )

    def weights(self, directory: Path) -> list[dict[str, Any]]:
        """See ``ModelFolders.weights``."""
        folder = directory / WEIGHTS_DIRNAME
        return [
            {"name": p.relative_to(folder).as_posix(), "size": p.stat().st_size}
            for p in sorted(folder.rglob("*")) if p.is_file() and not is_hidden(p, directory)
        ]
