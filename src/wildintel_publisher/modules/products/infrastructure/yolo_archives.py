"""A YOLO dataset that comes in a zip, from this computer or from an address, extracted into a folder of the app."""
from __future__ import annotations

import errno
import shutil
import zipfile
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

import httpx

from wildintel_publisher.modules.products.domain.yolo_source import has_credentials, source_kind
from wildintel_publisher.modules.products.infrastructure.yolo_ndjson import convert_ndjson
from wildintel_publisher.shared.archives import extract_all
from wildintel_publisher.shared.errors import InvalidProduct, NotEnoughSpace, SourceError

DATA_YAML = "data.yaml"
_TIMEOUT = 60  # seconds without receiving anything


def _download(url: str, target: Path) -> None:
    """Downloads a zip, checking first that its announced size fits.

    Args:
        url: The address.
        target: The file.

    Raises:
        SourceError: it cannot be downloaded.
        NotEnoughSpace: it does not fit.
    """
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=_TIMEOUT) as response:
            if response.status_code != 200:
                raise SourceError(f"Could not download {url}: HTTP {response.status_code}.")
            announced = int(response.headers.get("content-length") or 0)
            if announced > shutil.disk_usage(target.parent).free:
                raise NotEnoughSpace(f"Not enough disk space to download the zip: it weighs {announced / 1e9:.1f} GB.")
            with target.open("wb") as f:
                for chunk in response.iter_bytes():
                    f.write(chunk)
    except httpx.HTTPError as exc:
        raise SourceError(f"Could not download {url}: {exc}") from exc


def dataset_folder(extracted: Path) -> Path:
    """The folder of the dataset inside an extracted zip: its root, or the only folder it holds.

    Args:
        extracted: Where the zip was extracted.

    Returns:
        The folder with data.yaml.

    Raises:
        InvalidProduct: there is no data.yaml in either place.
    """
    if (extracted / DATA_YAML).is_file():
        return extracted
    folders = [p for p in extracted.iterdir() if p.is_dir() and p.name != "__MACOSX" and not p.name.startswith(".")]
    if len(folders) == 1 and (folders[0] / DATA_YAML).is_file():
        return folders[0]
    raise InvalidProduct("The zip has no data.yaml at its root, nor inside a single folder.")


def ndjson_in(folder: Path) -> Path | None:
    """The NDJSON file a folder stands for: it has no data.yaml and holds one NDJSON file at its root.

    Args:
        folder: What was given.

    Returns:
        The file; None if the folder is a dataset as it is, or has none.

    Raises:
        InvalidProduct: it has several, so that there is no telling which.
    """
    if not folder.is_dir() or (folder / DATA_YAML).exists():
        return None
    try:
        found = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".ndjson" and not p.name.startswith("."))
    except OSError:
        return None
    if len(found) > 1:
        names = ", ".join(p.name for p in found)
        raise InvalidProduct(f"{folder} has no data.yaml and holds several NDJSON files ({names}): give the one to read.")
    return found[0] if found else None


def extract_source(source: str, target: Path, *, find: Callable[[Path], Path] = dataset_folder) -> Path:
    """Extracts the zip of a dataset, replacing what an earlier attempt left. An NDJSON file is read instead: its images are downloaded.

    Args:
        source: The zip or NDJSON file, or its address.
        target: The folder to extract into.
        find: Which folder inside the zip is the product's; a YOLO dataset's by default.

    Returns:
        The folder of the dataset.

    Raises:
        InvalidProduct: there is no such file, it is not a zip or it holds no dataset.
        SourceError: it cannot be downloaded.
        NotEnoughSpace: it does not fit.
    """
    remote = source_kind(source) == "url"
    ndjson = urlsplit(source).path.lower().endswith(".ndjson") if remote else source.lower().endswith(".ndjson")
    if remote and has_credentials(source):
        raise InvalidProduct("Give an address with no user or password in it: only direct links are supported.")
    if not remote and not Path(source).expanduser().is_file():
        raise InvalidProduct(f"{source} does not exist or is not a file.")
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    downloaded = target.parent / f"{target.name}.zip"
    try:
        if remote:
            _download(source, downloaded)
        archive = downloaded if remote else Path(source).expanduser()
        if ndjson and find is dataset_folder:  # one file that describes the dataset: its images are downloaded
            return convert_ndjson(archive, target)
        if not zipfile.is_zipfile(archive):
            hint = " A link to a web page about the file does not work: it must download the zip itself." if remote else ""
            raise InvalidProduct(f"{source} is not a zip archive.{hint}")
        with zipfile.ZipFile(archive) as zf:
            extract_all(zf, target)
        return find(target)
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        shutil.rmtree(target, ignore_errors=True)
        if isinstance(exc, (InvalidProduct, SourceError, NotEnoughSpace)):
            raise
        if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
            raise NotEnoughSpace("The disk filled up while reading the zip.") from exc
        # A damaged zip, or one protected with a password.
        raise InvalidProduct(f"Could not read the zip {source}: {exc}") from exc
    finally:
        downloaded.unlink(missing_ok=True)  # only the extracted dataset is needed
