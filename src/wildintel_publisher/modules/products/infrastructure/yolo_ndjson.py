"""A YOLO dataset written as one Ultralytics NDJSON file, turned into the folders the rest of the app reads.

The file holds no images, only the address of each one: they are downloaded, and the labels and a data.yaml are written beside them,
as ``images/<split>`` and ``labels/<split>``.
"""
from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import yaml

from wildintel_publisher.shared.errors import InvalidProduct, SourceError

SPLITS = ("train", "val", "test")
_ALIASES = {"valid": "val", "validation": "val"}
_TIMEOUT = 60  # seconds without receiving anything
_WORKERS = 6
_EXPIRED = (401, 403, 410)


def _split_of(name: Any, line: int) -> str:
    """The split an image belongs to.

    Args:
        name: What the file says.
        line: Its line, to tell where a problem is.

    Returns:
        ``train``, ``val`` or ``test``.

    Raises:
        InvalidProduct: it is none of them.

    Examples:
        >>> _split_of("valid", 2), _split_of("train", 3)
        ('val', 'train')
    """
    split = _ALIASES.get(str(name).strip().lower(), str(name).strip().lower())
    if split not in SPLITS:
        raise InvalidProduct(f"Line {line}: the split {name!r} is not train, val or test.")
    return split


def _class_names(header: dict) -> dict[int, str]:
    """The classes of the first line, as a number and a name each.

    Args:
        header: The first line.

    Returns:
        The names by number.

    Raises:
        InvalidProduct: there are none, or a number is not a whole one.

    Examples:
        >>> _class_names({"class_names": {"0": "deer", "1": "fox"}}), _class_names({"class_names": ["a", "b"]})
        ({0: 'deer', 1: 'fox'}, {0: 'a', 1: 'b'})
    """
    raw = header.get("class_names")
    if isinstance(raw, list):
        raw = dict(enumerate(raw))
    if not isinstance(raw, dict) or not raw:
        raise InvalidProduct("The first line of the NDJSON file has no class_names.")
    try:
        return {int(key): str(name) for key, name in raw.items()}
    except (TypeError, ValueError) as exc:
        raise InvalidProduct("The class numbers of the NDJSON file must be whole numbers.") from exc


def read_ndjson(text: str) -> tuple[dict, list[dict]]:
    """Reads and checks the lines of an NDJSON file.

    Args:
        text: The whole file.

    Returns:
        The first line (the dataset) and the image lines.

    Raises:
        InvalidProduct: it is not NDJSON of a detection dataset, or an image is not well described.

    Examples:
        >>> header, images = read_ndjson('{"type": "dataset", "class_names": {"0": "a"}}\\n{"type": "image", "file": "a.jpg", "split": "train"}')
        >>> header["type"], [i["file"] for i in images]
        ('dataset', ['a.jpg'])
    """
    lines = [(number, line) for number, line in enumerate(text.splitlines(), 1) if line.strip()]
    if not lines:
        raise InvalidProduct("The NDJSON file is empty.")
    records: list[tuple[int, dict]] = []
    for number, line in lines:
        try:
            record = json.loads(line)
        except ValueError as exc:
            raise InvalidProduct(f"Line {number} of the NDJSON file is not JSON.") from exc
        if not isinstance(record, dict):
            raise InvalidProduct(f"Line {number} of the NDJSON file is not a JSON object.")
        records.append((number, record))
    header = records[0][1]
    if header.get("type") != "dataset":
        raise InvalidProduct('The first line of the NDJSON file must be the dataset: {"type": "dataset", …}.')
    if header.get("task", "detect") != "detect":
        raise InvalidProduct(f"Only object detection datasets are supported, and this one is for {header['task']!r}.")
    images = [{**record, "_line": number} for number, record in records[1:] if record.get("type") == "image"]
    if not images:
        raise InvalidProduct("The NDJSON file describes no image.")
    return header, images


def _label_lines(image: dict, classes: dict[int, str]) -> list[str]:
    """The lines of the label file of an image.

    Args:
        image: Its line.
        classes: The classes of the dataset.

    Returns:
        ``class x_center y_center width height`` for each box.

    Raises:
        InvalidProduct: a box is not well written.

    Examples:
        >>> _label_lines({"file": "a.jpg", "_line": 2, "annotations": {"boxes": [[1, 0.5, 0.5, 0.2, 0.1]]}}, {1: "fox"})
        ['1 0.500000 0.500000 0.200000 0.100000']
    """
    boxes = (image.get("annotations") or {}).get("boxes") or []
    lines = []
    for box in boxes:
        try:
            cls, *numbers = box
            values = [float(n) for n in numbers]
            number = float(cls)
        except (TypeError, ValueError) as exc:
            raise InvalidProduct(f"Line {image['_line']}: a box of {image['file']} is not [class, x, y, width, height].") from exc
        if isinstance(cls, bool) or not number.is_integer():  # int() would make another class of it
            raise InvalidProduct(f"Line {image['_line']}: the class of a box of {image['file']} is {cls!r}, not a whole number.")
        cls = int(number)
        if len(values) != 4 or not all(0 <= v <= 1 for v in values):
            raise InvalidProduct(f"Line {image['_line']}: a box of {image['file']} needs four numbers between 0 and 1.")
        if cls not in classes:
            raise InvalidProduct(f"Line {image['_line']}: {image['file']} has a box of class {cls}, which the dataset does not list.")
        lines.append(f"{cls} " + " ".join(f"{v:.6f}" for v in values))
    return lines


def _fetch(client: httpx.Client, url: str, file: str, target: Path) -> None:
    """Downloads an image. Its address is not told in an error, as a signed one holds a secret.

    Args:
        client: The HTTP client.
        url: The address.
        file: The name of the image.
        target: Where it is kept.

    Raises:
        SourceError: it cannot be downloaded.
    """
    try:
        with client.stream("GET", url, follow_redirects=True) as response:
            if response.status_code in _EXPIRED:
                raise SourceError(
                    f"{file} cannot be downloaded (HTTP {response.status_code}): its address has probably expired. "
                    "Export the dataset again from where it came from."
                )
            if response.status_code != 200:
                raise SourceError(f"{file} cannot be downloaded: HTTP {response.status_code}.")
            with target.open("wb") as handle:
                for chunk in response.iter_bytes():
                    handle.write(chunk)
    except httpx.HTTPError as exc:
        raise SourceError(f"{file} cannot be downloaded: {type(exc).__name__}.") from exc


def convert_ndjson(source: Path, target: Path) -> Path:
    """Builds the folders of a dataset from its NDJSON file, downloading its images.

    What an earlier attempt left in ``target`` is replaced, and a failure leaves nothing there.

    Args:
        source: The NDJSON file.
        target: The folder to build the dataset in.

    Returns:
        The folder of the dataset.

    Raises:
        InvalidProduct: the file is not a detection dataset.
        SourceError: an image cannot be downloaded.
    """
    try:
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidProduct(f"{source.name} cannot be read as text: {exc}") from exc
    header, images = read_ndjson(text)
    classes = _class_names(header)
    seen: set[tuple[str, str]] = set()
    labelled: dict[tuple[str, str], str] = {}  # the image of each label file, as a file system that ignores case sees it
    jobs = []
    for image in images:
        file, line = str(image.get("file") or ""), image["_line"]
        if not file or Path(file).name != file or file.startswith("."):
            raise InvalidProduct(f"Line {line}: {file!r} is not the name of a file.")
        split = _split_of(image.get("split"), line)
        if (split, file) in seen:
            raise InvalidProduct(f"Line {line}: {file} is twice in {split}.")
        seen.add((split, file))
        other = labelled.setdefault((split, Path(file).stem.casefold()), file)
        if other != file:
            raise InvalidProduct(f"Line {line}: {file} and {other} of {split} would share the label file; rename one of them.")
        url = str(image.get("url") or "")
        if not url.lower().startswith(("http://", "https://")):
            raise InvalidProduct(f"Line {line}: {file} has no web address (url) to download it from.")
        jobs.append((split, file, url, _label_lines(image, classes)))

    shutil.rmtree(target, ignore_errors=True)
    try:
        for split in {job[0] for job in jobs}:
            (target / "images" / split).mkdir(parents=True)
            (target / "labels" / split).mkdir(parents=True)
        for split, file, _, lines in jobs:
            (target / "labels" / split / f"{Path(file).stem}.txt").write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        with httpx.Client(timeout=_TIMEOUT) as client, ThreadPoolExecutor(_WORKERS) as pool:
            futures = [pool.submit(_fetch, client, url, file, target / "images" / split / file) for split, file, url, _ in jobs]
            for future in futures:
                future.result()  # the first failure, in the order of the file
        data: dict[str, Any] = {split: f"images/{split}" for split in SPLITS if any(job[0] == split for job in jobs)}
        data["names"] = dict(sorted(classes.items()))
        for key in ("name", "description"):
            if str(header.get(key) or "").strip():
                data["title" if key == "name" else key] = str(header[key]).strip()
        (target / "data.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target
