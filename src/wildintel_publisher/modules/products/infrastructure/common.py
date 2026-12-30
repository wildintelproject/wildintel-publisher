"""What the repositories share when they publish: hashing, templates, and reading, checking and filtering a Camtrap DP
(datapackage.json and its tables) and getting its images. None of it depends on where it is published.
"""
import csv
import gzip
import hashlib
import io
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Optional
from zipfile import ZipFile

import httpx
import requests
import tenacity
import yaml
from frictionless import validate as frictionless_validate
from frictionless import system as frictionless_system
from jinja2 import Environment, FileSystemLoader
from PIL import Image

from wildintel_publisher.shared import output
from wildintel_publisher.shared.folders import REPO_ROOT
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.products.domain import checksums, datapackage, limits, tables
from wildintel_publisher.modules.products.domain import citation as citation_rules
from wildintel_publisher.modules.products.domain.datapackage import CAMTRAP_DP_PROFILE_URL
from wildintel_publisher.modules.products.domain.tables import (  # noqa: F401
    FILE_NAME_COLUMN,
    FILE_PATH_COLUMN,
    FILE_PUBLIC_COLUMN,
    IMAGE_SHARD_HEX_CHARS,
    IMAGES_DIRNAME,
    LATITUDE_COLUMN,
    LONGITUDE_COLUMN,
    MEDIA_ID_COLUMN,
    TRUTHY_VALUES,
)
from wildintel_publisher.modules.products.domain.tables import image_bucket as _image_bucket
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_COORDINATE_DECIMALS
from wildintel_publisher.modules.products.domain.citation import (  # noqa: F401
    format_apa_author,
    format_apa_citation,
    format_copyright,
    hf_size_category,
)
from wildintel_publisher.modules.products.domain.contributors import (  # noqa: F401
    PRIVATE_LICENSE_PLACEHOLDER,
    resolve_authors,
    resolve_contact,
    resolve_copyright_holders,
    resolve_license,
    resolve_publisher,
)
from wildintel_publisher.modules.products.domain.limits import GB, gb_to_bytes  # noqa: F401
from wildintel_publisher.shared.errors import InvalidProduct, InvalidRequest


TEMPLATES_ROOT = REPO_ROOT / "templates"

DATAPACKAGE_FILENAME = "datapackage.json"
DEPLOYMENTS_CSV_FILENAME = "deployments.csv"
MEDIA_CSV_FILENAME = "media.csv"
OBSERVATIONS_CSV_FILENAME = "observations.csv"
# ~1.1 km at the equator — coarse enough to obscure the exact deployment
# point, still regionally useful. See anonymize_deployment_coordinates.

LOCAL_ZIP_FILENAME = "camtrapdp-local.zip"
REMOTE_ZIP_FILENAME = "camtrapdp-remote.zip"
DEFAULT_IMAGE_TIMEOUT = 60
DEFAULT_DOWNLOAD_WORKERS = 4   # same as TrapperSettings.download_workers' own default

def retrying(
    attempts: int, wait_seconds: float, retry_on: type[BaseException] | tuple[type[BaseException], ...] = Exception,
) -> tenacity.Retrying:
    """The retry policy of every network call that is retried (Trapper, and the images of S3).

    The wait doubles each time, and the last error is raised as it is, not wrapped by tenacity. Only what is passing should be
    retried: a refused credential fails the same way every time.

    Used as ``for attempt in retrying(...): with attempt: ...``.

    Args:
        attempts: Tries in all; 1 or less means no retry.
        wait_seconds: Base wait between tries.
        retry_on: The errors that are retried.

    Returns:
        The policy.
    """
    return tenacity.Retrying(
        stop=tenacity.stop_after_attempt(max(1, attempts)),
        wait=tenacity.wait_exponential(multiplier=max(0.0, wait_seconds), min=max(0.0, wait_seconds)),
        retry=tenacity.retry_if_exception_type(retry_on),
        reraise=True,
    )


# Los 4 ficheros que de verdad componen un camtrapdp (datapackage.json + sus
# 3 tablas) — usado por servicios que copian de un input_dir que puede traer
# de más (ej. si input_dir fuera la salida ya procesada de 'hfh prepare',
# que además tiene images/, camtrapdp-local.zip, su propio README/CITATION...;
# o el input_dir por defecto de 'trapper download', que además guarda el
# camtrapdp.zip original de Trapper, ya obsoleto tras filtrar media privada)
# — evita arrastrar ficheros ajenos o desactualizados al copiar.
CORE_CAMTRAPDP_FILES = [DATAPACKAGE_FILENAME, DEPLOYMENTS_CSV_FILENAME, MEDIA_CSV_FILENAME, OBSERVATIONS_CSV_FILENAME]

CHECKSUM_FILENAME = "checksums-sha256.txt"


def _export_note(output_dir: Path, kind: str) -> Path:
    """Where what is known of an export folder is kept: beside it, so that nothing of it is taken for a file of the product.

    Args:
        output_dir: The folder of the export.
        kind: ``files``, what the export wrote; ``unfinished``, what was there before an export that has not ended.

    Returns:
        The path.
    """
    folder = output_dir.resolve()
    return folder.parent / f".{folder.name}.export-{kind}"


def _remove_empty_folders(output_dir: Path, folders: set[Path]) -> None:
    """Removes those of the folders, and of the folders that hold them, that are left empty inside an export folder.

    Args:
        output_dir: The export folder, which stays.
        folders: Where files were removed from.
    """
    for folder in sorted({p for f in folders for p in (f, *f.parents)}, key=lambda p: len(p.parts), reverse=True):
        if folder != output_dir and folder.is_relative_to(output_dir) and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def remove_previous_export(output_dir: Path, *, protected: tuple[Path, ...] = ()) -> int:
    """Takes out of an export folder what an earlier export left there, so that nothing the product no longer has is published.

    Nothing that may be the user's is lost. A file is deleted only if the export wrote it and it has not changed since; one that
    changed, or that an export cut before ending may have left, is moved beside the folder, to ``.<folder>.export-set-aside``.
    Files added after a finished export stay, as do the records of the repositories.

    Args:
        output_dir: The folder.
        protected: Folders whose files are not touched.

    Returns:
        How many files were taken out.
    """
    root = output_dir.resolve()
    unfinished, manifest = _export_note(output_dir, "unfinished"), _export_note(output_dir, "files")
    if unfinished.is_file():  # cut before it could list what it wrote: all that was not there before may be its own
        kept = set(_names_in(unfinished))
        found = [p.relative_to(output_dir).as_posix() for p in output_dir.rglob("*") if p.is_file() or p.is_symlink()]
        listed = [("", name) for name in found if name not in kept]
    elif manifest.is_file():
        listed = [(checksum, name) for checksum, _, name in (line.partition("  ") for line in _names_in(manifest))]
    else:  # exported before lists were kept: what its checksums name is moved, never deleted, as it may not be ours
        listed = [("", line.partition("  ")[2]) for line in _names_in(output_dir / CHECKSUM_FILENAME)]
    guarded = tuple(p.resolve() for p in protected)
    folders: set[Path] = set()
    removed = aside = 0
    for checksum, name in listed:
        path = output_dir / name
        if not name or name in product.RECORD_FILENAMES or not (path.is_symlink() or path.is_file()):
            continue
        where = path.parent.resolve()
        if not where.is_relative_to(root) or any((where / path.name).is_relative_to(p) for p in guarded):
            continue
        if checksum and not path.is_symlink() and sha256_file(path) == checksum:
            path.unlink()
        else:
            target = first = _export_note(output_dir, "set-aside") / name
            number = 1
            while target.exists() or target.is_symlink():  # never over a copy moved there before
                number += 1
                target = first.with_name(f"{first.stem} ({number}){first.suffix}")
            target.parent.mkdir(parents=True, exist_ok=True)
            path.replace(target)
            aside += 1
        removed += 1
        folders.add(path.parent)
    unfinished.unlink(missing_ok=True)
    manifest.unlink(missing_ok=True)
    _remove_empty_folders(output_dir, folders)
    if aside:
        output.say(f"[yellow]⚠[/yellow] {aside} file(s) of an earlier export moved to {_export_note(output_dir, 'set-aside')}.")
    return removed


def _names_in(path: Path) -> list[str]:
    """The names a list of files holds, one to a line; none if there is no such list."""
    return path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []


def _inside(path: Path, folder: Path) -> bool:
    """Whether a path is a folder or is in it."""
    return path.resolve().is_relative_to(folder.resolve())


def ensure_output_dir(
    output_dir: Path, *, overwrite: bool, source: Optional[Path] = None, media_dir: Optional[Path] = None,
) -> None:
    """Makes the folder of an export.

    One with content is refused unless ``overwrite``, so that an export prepared before, or the wrong folder, is not overwritten
    silently.

    Args:
        output_dir: The folder.
        overwrite: Reuse it though it has content. What an earlier export left there is taken out first.
        source: The folder of the product: if it is this one or is inside it, its files are not touched.
        media_dir: Where the images are, protected the same way.

    Raises:
        InvalidRequest: it has content and ``overwrite`` is False.
    """
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise InvalidRequest(
            f"{output_dir} already exists and is not empty — pass --overwrite to reuse it "
            "anyway (existing files will be overwritten), or choose a different --output-dir."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        remove_previous_export(output_dir, protected=tuple(p for p in (source, media_dir) if p is not None and _inside(p, output_dir)))
    # Until the checksums are written: what was here before the export, so that one that is cut can be cleared later.
    there = sorted(p.relative_to(output_dir).as_posix() for p in output_dir.rglob("*") if p.is_file() or p.is_symlink())
    _export_note(output_dir, "unfinished").write_text("".join(f"{name}\n" for name in there), encoding="utf-8")


def copy_core_camtrapdp_files(source_dir: Path, target_dir: Path) -> None:
    """Copies datapackage.json and the three tables, and no media.

    What is missing is skipped. A table that is only there gzipped is copied so, for ``decompress_gzipped_tables`` to unpack.

    Args:
        source_dir: From.
        target_dir: To, made if needed.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    for filename in CORE_CAMTRAPDP_FILES:
        source = source_dir / filename
        if source.is_file():
            shutil.copy2(source, target_dir / filename)
            continue
        if filename == DATAPACKAGE_FILENAME:
            continue  # never itself gzip-compressed
        gz_source = source_dir / f"{filename}.gz"
        if gz_source.is_file():
            shutil.copy2(gz_source, target_dir / gz_source.name)


def decompress_gzipped_tables(output_dir: Path) -> None:
    """Unpacks in place the tables that come gzipped, as Trapper exports them by default.

    The ``.gz`` is removed and so is the mark of compression in datapackage.json, or a reader would unpack a plain file again.

    Args:
        output_dir: The folder of the package.
    """
    decompressed_names = set()
    for gz_path in output_dir.rglob("*.gz"):
        csv_path = gz_path.with_suffix("")
        with gzip.open(gz_path, "rb") as f_in, open(csv_path, "wb") as f_out:
            f_out.write(f_in.read())
        gz_path.unlink()
        output.say(f"  Decompressed {gz_path.name} -> {csv_path.name}")
        decompressed_names.add(csv_path.relative_to(output_dir).as_posix())

    if decompressed_names:
        _clear_datapackage_resource_compression(output_dir, decompressed_names)


def _clear_datapackage_resource_compression(output_dir: Path, decompressed_names: set) -> None:
    """Removes ``compression`` from the resources already unpacked.

    Trapper writes in ``path`` the name already unpacked; some exports end it in ``.gz``, which is covered too.

    Args:
        output_dir: The folder of the package.
        decompressed_names: The files unpacked.
    """
    datapackage_path = output_dir / DATAPACKAGE_FILENAME
    if not datapackage_path.is_file():
        return
    try:
        data = json.loads(datapackage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    if datapackage.clear_compression(data, decompressed_names):
        datapackage_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        output.say("  datapackage.json: removed the compression marker from the already-decompressed resources.")


_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_ROOT)),
    trim_blocks=True, lstrip_blocks=True,
)


def render_text_template(template_path: Path, **context: Any) -> str:
    """Renders a text template of ``templates/``.

    The environment is anchored there, so that a template can include another by its path.

    Args:
        template_path: The template, under ``templates/``.
        **context: Its values.

    Returns:
        The text.
    """
    relative_name = template_path.relative_to(TEMPLATES_ROOT).as_posix()
    template = _jinja_env.get_template(relative_name)
    return template.render(**context)


def sha256_file(path: Path, chunk_size_bytes: int = 8 * 1024 * 1024) -> str:
    """The SHA-256 of a file, read in pieces.

    Args:
        path: The file.
        chunk_size_bytes: Size of each piece.

    Returns:
        It, in hexadecimal.
    """
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size_bytes), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha1_file(path: Path, chunk_size_bytes: int = 8 * 1024 * 1024) -> str:
    """The SHA-1 of the content of a file, not of its name.

    S3 names each object by it, in the way git names its loose objects.

    Args:
        path: The file.
        chunk_size_bytes: Size of each piece.

    Returns:
        It, in hexadecimal.
    """
    digest = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size_bytes), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path: Path) -> tuple[list[str], list[dict]]:
    """Reads a table.

    Args:
        path: The file.

    Returns:
        Its columns and its rows.
    """
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    """Writes a table whole.

    Args:
        path: The file.
        fieldnames: The columns.
        rows: The rows.
    """
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _is_bookkeeping(path: Path, folder: Path) -> bool:
    """Whether a file of an export is one of the app's own records, which are in its root.

    Args:
        path: The file.
        folder: The export.

    Returns:
        True when so; a file of a folder with such a name is the dataset's.
    """
    return path.parent == folder and path.name in product.BOOKKEEPING_FILENAMES


def write_checksums(output_dir: Path) -> Path:
    """Writes checksums-sha256.txt with every file of an export.

    Neither itself nor the bookkeeping files such as metadata.json are listed: they are never uploaded.

    Args:
        output_dir: The folder of the package.

    Returns:
        The file.
    """
    path = output_dir / CHECKSUM_FILENAME
    with path.open("w", encoding="utf-8") as f:
        for file_path in sorted(output_dir.rglob("*")):
            if not file_path.is_file() or file_path == path or _is_bookkeeping(file_path, output_dir):
                continue
            rel = file_path.relative_to(output_dir).as_posix()
            f.write(f"{sha256_file(file_path)}  {rel}\n")
    _list_exported_files(output_dir)
    return path


def _list_exported_files(output_dir: Path) -> None:
    """Ends an export: keeps the list of the files it wrote, those that were not there before it.

    Only the first checksums of an export do it: what a file of the folder is cannot be told later.

    Args:
        output_dir: The folder of the export.
    """
    unfinished = _export_note(output_dir, "unfinished")
    if not unfinished.is_file():
        return
    before = set(_names_in(unfinished))
    names = sorted(p.relative_to(output_dir).as_posix() for p in output_dir.rglob("*") if p.is_file() or p.is_symlink())
    written = [name for name in names if name not in before and name not in product.RECORD_FILENAMES]
    _export_note(output_dir, "files").write_text(
        "".join(f"{sha256_file(output_dir / name)}  {name}\n" for name in written if (output_dir / name).is_file()), encoding="utf-8",
    )
    unfinished.unlink()


def check_repository_limits(
    output_dir: Path, *, repository: str, max_record_bytes: Optional[int], max_files: Optional[int],
    max_file_bytes: Optional[int], planned: Optional[list[tuple[str, int]]] = None,
) -> None:
    """Checks what is about to be uploaded, everything but the bookkeeping files, against the limits of a repository.

    Files not written yet can be counted too, so that a dataset that cannot fit fails before its archive is built. It is run again
    once the export is complete.

    Args:
        output_dir: The folder of the package.
        repository: Its name, for the message.
        max_record_bytes: Of the whole record; None for no limit.
        max_files: Number of files; None for no limit.
        max_file_bytes: Of one file; None for no limit.
        planned: (name, size) of files to come.

    Raises:
        LimitExceeded: a limit is passed.
    """
    files = [
        (p.name, p.stat().st_size) for p in output_dir.rglob("*")
        if p.is_file() and not _is_bookkeeping(p, output_dir)
    ] + list(planned or [])
    limits.check_limits(
        files, repository=repository, max_record_bytes=max_record_bytes, max_files=max_files, max_file_bytes=max_file_bytes,
    )


def update_checksums_entries(checksums_path: Path, updated_files: dict[str, Path]) -> bool:
    """Rewrites only the entries of some files in a checksums file already published.

    Unlike ``write_checksums`` it does not need every file of the export, which may be gone by the time a citation is patched. It
    never adds an entry.

    Args:
        checksums_path: The checksums file.
        updated_files: The local file of each path as listed.

    Returns:
        Whether the file changed.
    """
    original_text = checksums_path.read_text(encoding="utf-8")
    new_text = checksums.with_new_digests(original_text, {rel: sha256_file(path) for rel, path in updated_files.items()})
    if new_text == original_text:
        return False
    checksums_path.write_text(new_text, encoding="utf-8")
    return True


class _RepairedProfileSession(requests.Session):
    """What frictionless downloads with, mending on the way the Camtrap DP profile.

    The published profile of 1.0 refers to ``#$defs/version``, without the slash a reference needs: no package of that version
    could be validated.
    """

    def request(self, method: Any, url: Any, *args: Any, **kwargs: Any) -> requests.Response:
        response = super().request(method, url, *args, **kwargs)
        if str(url).endswith("/camtrap-dp-profile.json") and response.ok:
            response.raw = io.BytesIO(response.content.replace(b'"#$defs/', b'"#/$defs/'))
            response._content, response._content_consumed = False, False  # type: ignore[attr-defined]
            response.headers.pop("content-encoding", None)
            response.headers.pop("content-length", None)
        return response


def validate_camtrap_dp(output_dir: Path, *, patch_missing_profile: bool = True) -> None:
    """Checks datapackage.json and its tables against the official Camtrap DP schema, with frictionless.

    A package without ``profile`` would only be checked as a plain Data Package. By default it is added, for good, as the
    standard recommends: right for a copy this project builds what it publishes from. Without patching it is an error instead, for
    the throwaway extraction of an archive hosted elsewhere, which would otherwise pass while the real one does not.

    The errors go in the message of the exception too, as the web app only sees that.

    Args:
        output_dir: The folder of the package.
        patch_missing_profile: Add ``profile`` when missing.

    Raises:
        InvalidProduct: no datapackage.json, not JSON, no ``profile`` and not patched, or it does not pass.
    """
    datapackage_path = output_dir / DATAPACKAGE_FILENAME
    if not datapackage_path.is_file():
        raise InvalidProduct(f"{datapackage_path} not found — cannot validate the camtrapdp.")

    try:
        data = json.loads(datapackage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise InvalidProduct(f"{datapackage_path} is not valid JSON: {exc}") from exc

    if not data.get("profile"):
        if not patch_missing_profile:
            raise InvalidProduct(
                f"{datapackage_path} does not declare a \"profile\" — required for GBIF's own "
                f"CAMTRAP_DP crawler (and frictionless) to recognise this as a Camtrap DP package, "
                f"not just a generic Data Package. This archive is hosted externally, so it can't be "
                f'patched from here: add "profile": "{CAMTRAP_DP_PROFILE_URL}" to datapackage.json '
                "at the source and re-publish it there, or fetch/rebuild it through a source this "
                "project controls (Trapper, or a local directory) instead."
            )
        data["profile"] = CAMTRAP_DP_PROFILE_URL
        datapackage_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        output.say(f"  datapackage.json: added \"profile\": \"{CAMTRAP_DP_PROFILE_URL}\" (it didn't have one).")

    output.say("Validating the camtrapdp against the Camtrap DP schema (frictionless)...")
    with frictionless_system.use_context(http_session=_RepairedProfileSession()):
        report = frictionless_validate(str(datapackage_path))

    if report.valid:
        output.say("[green]✔  The camtrapdp is valid according to the Camtrap DP schema.[/green]")
        return

    output.say("[red]✘  The camtrapdp is not valid according to the Camtrap DP schema:[/red]")
    error_lines = []
    for _type, title, message in report.flatten(["type", "title", "message"]):
        line = f"{title}: {message}"
        output.say(f"  [red]•[/red] {line}")
        error_lines.append(line)

    # The errors above are also folded into the exception message itself —
    # not just printed to this console — since some callers (e.g. the web
    # backend's resolve_local_source/fetch_camtrap_dp_archive) only ever
    # surface str(exc) to their own caller (an HTTP response, eventually the
    # wizard's UI), which never sees this process's own stdout. Without this,
    # the web UI showed a generic "review the errors above" pointing at a
    # console the user has no access to, with the actual validation errors
    # visible only in the server's own logs.
    details = "\n".join(f"  - {line}" for line in error_lines) or "  (no details reported by frictionless)"
    raise InvalidProduct(
        f"The camtrapdp in {output_dir} does not pass Camtrap DP validation (frictionless):\n{details}"
    )


def read_datapackage_metadata(output_dir: Path) -> dict:
    """What publishing reads of datapackage.json.

    Args:
        output_dir: The folder of the package.

    Returns:
        See ``domain.datapackage.main_fields``; empty if there is none that can be read.
    """
    datapackage_path = output_dir / DATAPACKAGE_FILENAME
    if not datapackage_path.is_file():
        return {}
    try:
        data = json.loads(datapackage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return datapackage.main_fields(data)


def update_datapackage_fields(output_dir: Path, updates: dict) -> None:
    """Merges some fields into datapackage.json, keeping the rest.

    They are edited there and not in metadata.json because it is the source of truth of a Camtrap DP: edited before the metadata
    is generated, everything made from it takes the new values.

    Args:
        output_dir: The folder of the package.
        updates: The fields; a None changes nothing.
    """
    datapackage_path = output_dir / DATAPACKAGE_FILENAME
    data = datapackage.merged(json.loads(datapackage_path.read_text(encoding="utf-8")), updates)
    datapackage_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def write_homepage(output_dir: Path, url: str) -> None:
    """Sets ``homepage`` in datapackage.json.

    Hugging Face does it in mirror mode, so that a later step finds where the images are; not in link mode.

    Args:
        output_dir: The folder of the package.
        url: The address.
    """
    update_datapackage_fields(output_dir, {"homepage": url})


def citation_versions(urls: dict[str, str], *, timeout: int = 20) -> dict[str, str]:
    """The versions some published CITATION.cff say, fetched at once.

    Args:
        urls: The address by key.
        timeout: Seconds to wait for each.

    Returns:
        The version by key; those that can't be read are left out.
    """
    def fetch(item):
        """Reads the version of one citation.

        Args:
            item: Its key and address.

        Returns:
            The key and the version, or None.
        """
        key, url = item
        try:
            response = httpx.get(url, timeout=timeout, follow_redirects=True)
            data = yaml.safe_load(response.text) if response.status_code == 200 else None
        except Exception:
            return key, None
        return key, citation_rules.published_version(data)

    if not urls:
        return {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        return {key: version for key, version in pool.map(fetch, urls.items()) if version}


def fix_datapackage_license(
    output_dir: Path, *, license_id: str, license_name: Optional[str] = None, license_url: Optional[str] = None,
) -> None:
    """Gives a licence, in place, to the scopes (``data``, ``media``) with none or with Trapper's placeholder.

    The three sources of a Camtrap DP call it, as an export of Trapper may arrive through any of them. Nothing happens without a
    datapackage.json that can be read.

    Args:
        output_dir: The folder of the package.
        license_id: The licence.
        license_name: Its name.
        license_url: Its address.
    """
    datapackage_path = output_dir / DATAPACKAGE_FILENAME
    if not datapackage_path.is_file():
        return
    try:
        data = json.loads(datapackage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    scopes = datapackage.add_missing_licenses(
        data, license_id=license_id, license_name=license_name, license_url=license_url,
    )
    if not scopes:
        return
    datapackage_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    output.say(f"  datapackage.json: license '{license_id}' added for scope(s) {', '.join(scopes)}.")


def keep_only_public_media(output_dir: Path) -> set:
    """Rewrites media.csv with only the public media.

    Args:
        output_dir: The folder of the package.

    Returns:
        The ids kept, to filter the observations with.

    Raises:
        InvalidProduct: no media.csv, or without the ``filePublic`` column.
    """
    media_csv = output_dir / MEDIA_CSV_FILENAME
    if not media_csv.is_file():
        raise InvalidProduct(f"{media_csv} not found inside the copied Camtrap DP package.")

    fieldnames, rows = read_csv(media_csv)
    if FILE_PUBLIC_COLUMN not in fieldnames:
        raise InvalidProduct(
            f"{media_csv} does not have the '{FILE_PUBLIC_COLUMN}' column — cannot "
            "distinguish public from non-public media."
        )

    public_rows = tables.public_media(rows)
    write_csv(media_csv, fieldnames, public_rows)
    output.say(
        f"  {MEDIA_CSV_FILENAME}: {len(rows) - len(public_rows)} non-public media row(s) removed, {len(public_rows)} remain."
    )
    if MEDIA_ID_COLUMN in fieldnames:
        return {row[MEDIA_ID_COLUMN] for row in public_rows}
    return set()


def drop_observations_of_removed_media(output_dir: Path, public_media_ids: set) -> None:
    """Removes the observations of media no longer there; those of no media stay.

    Args:
        output_dir: The folder of the package.
        public_media_ids: The ids kept.
    """
    observations_csv = output_dir / OBSERVATIONS_CSV_FILENAME
    media_csv = output_dir / MEDIA_CSV_FILENAME
    # No ids kept may mean that all media were private, whose observations must go, or that there is no table to tell by.
    if not observations_csv.is_file() or not public_media_ids and not (
        media_csv.is_file() and MEDIA_ID_COLUMN in read_csv(media_csv)[0]
    ):
        return
    fieldnames, rows = read_csv(observations_csv)
    if MEDIA_ID_COLUMN not in fieldnames:
        return
    kept_rows = tables.observations_of(rows, public_media_ids)
    removed = len(rows) - len(kept_rows)
    if removed:
        write_csv(observations_csv, fieldnames, kept_rows)
        output.say(f"  {OBSERVATIONS_CSV_FILENAME}: {removed} non-public media row(s) removed, {len(kept_rows)} remain.")


# The block of datapackage.json where this tool says what it did to the package. Extra properties pass the Camtrap DP schema.
PUBLISHER_BLOCK = "wildintelPublisher"


def record_preprocessing(output_dir: Path, **done: object) -> None:
    """Says in datapackage.json what was done to the package before it was published.

    The published package is not the one that came in, and whoever reads it has to be able to tell: coordinates rounded, media ids
    replaced. Nothing happens without a datapackage.json.

    Args:
        output_dir: The folder of the package.
        done: What was done, under ``wildintelPublisher.preprocessing``.
    """
    path = output_dir / DATAPACKAGE_FILENAME
    if not path.is_file():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault(PUBLISHER_BLOCK, {}).setdefault("preprocessing", {}).update(done)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def make_working_copy(source_dir: Path, work_dir: Path) -> Path:
    """A copy of a package to transform, so that the original is never changed.

    The four small files are copied. The images are not: they are linked (hard links, which take no space) or copied where that is not
    possible, and they are never rewritten in place.

    Args:
        source_dir: The package.
        work_dir: Where the copy goes: it must not have anything in it.

    Returns:
        ``work_dir``.

    Raises:
        InvalidRequest: ``work_dir`` has files in it already (it is never emptied), or is inside the package.
    """
    if work_dir.exists() and any(work_dir.iterdir()):
        raise InvalidRequest(f"{work_dir} is not empty: use an empty folder, or remove it first (it is not emptied for you).")
    if source_dir.resolve() in (work_dir.resolve(), *work_dir.resolve().parents):
        raise InvalidRequest(f"{work_dir} is the package or inside it: use another folder.")
    copy_core_camtrapdp_files(source_dir, work_dir)
    images = source_dir / IMAGES_DIRNAME
    if images.is_dir():
        for image in sorted(p for p in images.rglob("*") if p.is_file()):
            target = work_dir / image.relative_to(source_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            _link_or_copy(image, target)
    return work_dir


def make_file_names_distinct(output_dir: Path) -> int:
    """Gives its own ``fileName`` to each file of media.csv: images are stored by name, and cameras repeat them.

    A row whose name another file already has is renamed after its media id; rows of one same file keep their name. Nothing
    happens without the table or its columns.

    Args:
        output_dir: The folder of the package, a copy that may be changed.

    Returns:
        How many rows were renamed.
    """
    media_csv = output_dir / MEDIA_CSV_FILENAME
    if not media_csv.is_file():
        return 0
    fieldnames, rows = read_csv(media_csv)
    if FILE_NAME_COLUMN not in fieldnames or FILE_PATH_COLUMN not in fieldnames:
        return 0
    owners: dict[str, str] = {}
    renamed = 0
    for row in rows:
        name, path = row.get(FILE_NAME_COLUMN), row.get(FILE_PATH_COLUMN) or ""
        if not name or owners.setdefault(name.lower(), path) == path:
            continue
        stem, suffix = Path(name).stem, Path(name).suffix
        marker = re.sub(r"[^A-Za-z0-9-]", "-", row.get(MEDIA_ID_COLUMN) or "") or "copy"
        new, number = f"{stem}_{marker}{suffix}", 2
        while owners.setdefault(new.lower(), path) != path:
            new, number = f"{stem}_{marker}_{number}{suffix}", number + 1
        row[FILE_NAME_COLUMN] = new
        renamed += 1
    if renamed:
        # Written apart and swapped in: a write that is cut must not leave the user's table halfway.
        partial = media_csv.with_name(f".{media_csv.name}.tmp")
        write_csv(partial, fieldnames, rows)
        partial.replace(media_csv)
        output.say(f"  {MEDIA_CSV_FILENAME}: {renamed} file(s) with a repeated fileName renamed, so that none overwrites another.")
    return renamed


def coordinates_are_anonymised(package_dir: Path) -> bool:
    """Whether a package says its coordinates were rounded, so that nothing published with it may say the exact place.

    Args:
        package_dir: The folder of the package.

    Returns:
        True when so.
    """
    path = package_dir / DATAPACKAGE_FILENAME
    if not path.is_file():
        return False
    block = json.loads(path.read_text(encoding="utf-8")).get(PUBLISHER_BLOCK) or {}
    return "coordinates_rounded_decimals" in (block.get("preprocessing") or {})


def anonymize_deployment_coordinates(output_dir: Path, *, decimals: int = DEFAULT_COORDINATE_DECIMALS) -> int:
    """Rounds the coordinates of deployments.csv, so that every repository publishes the same ones.

    Nothing happens without the table or its columns.

    Args:
        output_dir: The folder of the package.
        decimals: Decimals kept.

    Returns:
        How many rows were rounded.
    """
    deployments_csv = output_dir / DEPLOYMENTS_CSV_FILENAME
    if not deployments_csv.is_file():
        return 0
    fieldnames, rows = read_csv(deployments_csv)
    if LATITUDE_COLUMN not in fieldnames or LONGITUDE_COLUMN not in fieldnames:
        return 0
    rounded = tables.round_coordinates(rows, decimals)
    # Noted even when the table already had that precision: the images may still say the exact place.
    record_preprocessing(output_dir, coordinates_rounded_decimals=decimals)
    if rounded:
        write_csv(deployments_csv, fieldnames, rows)
        output.say(f"  {DEPLOYMENTS_CSV_FILENAME}: {rounded} deployment(s) coordinates rounded to {decimals} decimal(s).")
    return rounded


def randomize_media_ids(output_dir: Path, *, domain: str = "localhost") -> int:
    """Replaces the media ids that are not UUIDs, in media.csv and in the observations that refer to them.

    The new id is derived from the domain and the old one, so two sources with the same numbers do not collide and doing it again
    gives the same ids. A UUID is left as it is, so the wizard can call it again after "Back". Nothing happens without the table or
    its column.

    Args:
        output_dir: The folder of the package.
        domain: Usually that of the Trapper server or of the source.

    Returns:
        How many ids were replaced.
    """
    media_csv = output_dir / MEDIA_CSV_FILENAME
    if not media_csv.is_file():
        return 0
    fieldnames, rows = read_csv(media_csv)
    if MEDIA_ID_COLUMN not in fieldnames:
        return 0
    replaced = tables.replace_media_ids(rows, domain)
    if not replaced:
        return 0
    write_csv(media_csv, fieldnames, rows)
    record_preprocessing(output_dir, media_ids_randomized=True, media_id_domain=domain)
    output.say(f"  {MEDIA_CSV_FILENAME}: {len(replaced)} mediaID(s) replaced with UUIDs derived from {domain!r}.")

    observations_csv = output_dir / OBSERVATIONS_CSV_FILENAME
    if observations_csv.is_file():
        obs_fieldnames, obs_rows = read_csv(observations_csv)
        if MEDIA_ID_COLUMN in obs_fieldnames:
            updated = tables.apply_media_ids(obs_rows, replaced)
            if updated:
                write_csv(observations_csv, obs_fieldnames, obs_rows)
                output.say(f"  {OBSERVATIONS_CSV_FILENAME}: {updated} mediaID reference(s) updated to match.")

    return len(replaced)


def write_license(
    template_file: Path, output_dir: Path, *, license_id: str, license_name: str, license_url: str,
    product_type: str,
) -> Path:
    """Writes LICENSE from its template; the camera trap paragraph only for a Camtrap DP.

    Args:
        template_file: The template.
        output_dir: The export.
        license_id: The licence.
        license_name: Its name.
        license_url: Its address.
        product_type: The type.

    Returns:
        The file.
    """
    path = output_dir / "LICENSE"
    text = render_text_template(
        template_file,
        license_id=license_id,
        license_name=license_name,
        license_url=license_url,
        product_type=product_type,
    )
    path.write_text(text, encoding="utf-8")
    return path


def write_citation(
    template_file: Path, output_dir: Path, *,
    title: str, message: str | None, authors: list, version: str, date_released: str,
    license_id: str, repository_code: str | None,
    contact: list | None = None,
    publisher: dict | None = None,
    copyright_holders: list[str] | None = None,
    url: str | None = None, doi: str | None = None,
    identifiers: list | None = None, notes: str | None = None, keywords: list[str] | None = None,
    product_type: str | None = None,
) -> Path:
    """Writes CITATION.cff from its template.

    ``url``, ``doi``, ``identifiers`` and ``notes`` are not known yet when it is written; they are patched into the YAML later, and
    declared here so that they are seen. CITATION.cff has no publisher or copyright at its root, only inside a reference, so both go
    in ``preferred-citation``, which is left out when there is neither.

    Args:
        template_file: The template.
        output_dir: The export.
        title: Title.
        message: Message of the citation.
        authors: Authors.
        version: Version.
        date_released: ``YYYY-MM-DD``.
        license_id: Licence.
        repository_code: Address of the source code.
        contact: Contacts; left out if none.
        publisher: Publisher, or None.
        copyright_holders: Who holds the rights.
        url: Address.
        doi: DOI.
        identifiers: Other identifiers.
        notes: Notes.
        keywords: Keywords; left out if none.
        product_type: The type of the product, which says whether CITATION.cff describes software or a dataset.

    Returns:
        The file.
    """
    path = output_dir / "CITATION.cff"
    text = render_text_template(
        template_file,
        cff_version="1.2.0",
        title=title,
        message=message,
        citation_type=citation_rules.citation_kind(product_type)[0],
        authors=authors,
        contact=contact,
        preferred_citation=citation_rules.preferred_citation(
            title=title, authors=authors, version=version, date_released=date_released, publisher=publisher,
            copyright_holders=copyright_holders, product_type=product_type,
        ),
        version=version,
        date_released=date_released,
        license_id=license_id,
        repository_code=repository_code,
        url=url,
        doi=doi,
        identifiers=identifiers,
        notes=notes,
        keywords=keywords,
    )
    path.write_text(text, encoding="utf-8")
    return path


def patch_citation_with_identifier(
    citation_path: Path, *, value: str, kind: str, url: Optional[str], description: str,
    allow_as_primary: bool = True,
) -> bool:
    """Writes a DOI or PID in a CITATION.cff already written. See ``domain.citation.with_identifier``.

    Args:
        citation_path: The file.
        value: The identifier.
        kind: ``doi``, or another.
        url: Its address.
        description: What it is, which tells it apart.
        allow_as_primary: Whether it may be the main one.

    Returns:
        Whether the file changed, so that its checksum is made again; False if there is none.
    """
    if not citation_path.is_file():
        return False
    original_text = citation_path.read_text(encoding="utf-8")
    citation = citation_rules.with_identifier(
        yaml.safe_load(original_text) or {}, value=value, kind=kind, url=url, description=description,
        allow_as_primary=allow_as_primary,
    )
    new_text = yaml.safe_dump(citation, sort_keys=False, allow_unicode=True)
    if new_text == original_text:
        return False
    citation_path.write_text(new_text, encoding="utf-8")
    return True


def patch_readme_citation_url(readme_path: Path, url: str) -> bool:
    """Replaces the address in the "## Citation" of a README with another, whatever it was.

    A repository without a DOI of its own may get one from another well after its README was written, even in a later run, so it
    can be done again.

    Args:
        readme_path: The README.
        url: The address.

    Returns:
        Whether it changed.
    """
    if not readme_path.is_file():
        return False
    text = readme_path.read_text(encoding="utf-8")
    new_text = citation_rules.with_readme_citation_url(text, url)
    if new_text == text:
        return False
    readme_path.write_text(new_text, encoding="utf-8")
    return True


def _warn_kept_paths(missing: list[str], was_not: str) -> None:
    """Says which media kept their ``filePath``.

    Args:
        missing: Their file names.
        was_not: What did not happen to the file.
    """
    if missing:
        output.say(
            f"  [yellow]{len(missing)} row(s) of media.csv keep their original filePath "
            f"(the file was not {was_not}): {', '.join(missing[:5])}"
            + (", ..." if len(missing) > 5 else "") + "[/yellow]"
        )


def rewrite_media_filepaths_to_hfh(output_dir: Path, repo_id: str, *, images_dirname: str = IMAGES_DIRNAME) -> int:
    """Points ``filePath`` of media.csv to the address each file has on Hugging Face Hub.

    If the images are in the export, only those there are pointed to; if there are none at all, every row is, trusting that the
    files are on the Hub already.

    Args:
        output_dir: The folder of the package.
        repo_id: The dataset.
        images_dirname: Folder of the images.

    Returns:
        How many rows changed.
    """
    media_csv = output_dir / MEDIA_CSV_FILENAME
    fieldnames, rows = read_csv(media_csv)
    if FILE_PATH_COLUMN not in fieldnames or FILE_NAME_COLUMN not in fieldnames:
        return 0

    images_dir = output_dir / images_dirname
    check_local = images_dir.is_dir()

    def address_of(file_name: str) -> str | None:
        """The new address of a file.

        Args:
            file_name: The file.

        Returns:
            It, or None to keep the one it has.
        """
        if check_local and not (images_dir / tables.image_bucket(file_name) / file_name).is_file():
            return None
        return tables.hfh_media_url(repo_id, file_name, images_dirname=images_dirname)

    rewritten, missing = tables.point_media_to(rows, address_of)
    write_csv(media_csv, fieldnames, rows)
    _warn_kept_paths(missing, f"downloaded to {images_dirname}/")
    return rewritten


def rewrite_media_filepaths_to_s3(
    output_dir: Path, content_hashes: dict[str, str], url_for_file: Callable[[str], str],
) -> int:
    """Points ``filePath`` of media.csv to where each file was uploaded on a bucket.

    Keyed by the content of the file, so only the rows of an uploaded file change. It reads no file.

    Args:
        output_dir: The folder of the package.
        content_hashes: The SHA-1 of the content of each file name.
        url_for_file: Gives the public address of a hash.

    Returns:
        How many rows changed.
    """
    media_csv = output_dir / MEDIA_CSV_FILENAME
    fieldnames, rows = read_csv(media_csv)
    if FILE_PATH_COLUMN not in fieldnames or FILE_NAME_COLUMN not in fieldnames:
        return 0

    def address_of(file_name: str) -> str | None:
        """The new address of a file.

        Args:
            file_name: The file.

        Returns:
            It, or None to keep the one it has.
        """
        content_hash = content_hashes.get(file_name)
        return None if content_hash is None else url_for_file(content_hash)

    rewritten, missing = tables.point_media_to(rows, address_of)
    write_csv(media_csv, fieldnames, rows)
    _warn_kept_paths(missing, "uploaded to the bucket")
    return rewritten


def _link_or_copy(source: Path, destination: Path) -> None:
    """Hard links a file, or copies it where it can't.

    A link takes no space, and is safe: the one thing that rewrites an image writes a new file and swaps it in. A
    destination that is there already may be a link to another file: its name is removed, never written over.

    Args:
        source: The file.
        destination: The new name.
    """
    if destination.exists():
        if destination.samefile(source):
            return
        destination.unlink()
    try:
        destination.hardlink_to(source)
    except OSError:
        shutil.copy2(source, destination)


def _put_whole(destination: Path, write: Callable[[Path], object]) -> None:
    """Makes a file under another name and then gives it its own: one that is there is complete.

    Args:
        destination: The file.
        write: Makes it at the path it is given.
    """
    partial = destination.with_name(f"{destination.name}.part")
    try:
        write(partial)
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def download_public_images(
    output_dir: Path, *, input_dir: Path, images_dirname: str = IMAGES_DIRNAME, timeout: int = DEFAULT_IMAGE_TIMEOUT,
    cache_dir: Path | None = None, retry_attempts: int = 3, retry_wait_seconds: float = 2.0,
    only_public: bool = False, workers: int = DEFAULT_DOWNLOAD_WORKERS,
) -> dict[str, Any]:
    """Brings into the export the files media.csv lists.

    An ``filePath`` that is an http(s) address is downloaded; any other is a path within ``input_dir``. Each file goes in a
    subfolder of two characters, as the Hub refuses folders of more than 10,000. What is there already is skipped, and a file that
    fails does not stop the rest. With a cache, each file is got once and linked from it for every repository of a run.

    Args:
        output_dir: The folder of the package.
        input_dir: The source of the relative paths.
        images_dirname: Folder of the images.
        timeout: Seconds for each request.
        cache_dir: Shared by the repositories of a run, or None.
        retry_attempts: Tries in all of each download.
        retry_wait_seconds: Base wait between tries.
        only_public: Skip the rows not public, without changing media.csv.
        workers: How many at once. A file listed twice is got once.

    Returns:
        ``{"failures": [(fileName, reason), ...]}``.
    """
    media_csv = output_dir / MEDIA_CSV_FILENAME
    fieldnames, rows = read_csv(media_csv)
    failures: list[tuple[str, str]] = []
    if FILE_PATH_COLUMN not in fieldnames:
        output.say(f"  [yellow]{media_csv} does not have the '{FILE_PATH_COLUMN}' column — no image will be downloaded.[/yellow]")
        return {"failures": failures}
    if only_public and FILE_PUBLIC_COLUMN in fieldnames:
        rows = [row for row in rows if row.get(FILE_PUBLIC_COLUMN, "").strip().lower() in TRUTHY_VALUES]

    images_dir = output_dir / images_dirname
    images_dir.mkdir(parents=True, exist_ok=True)

    if not rows:
        output.say("  No public images to download.")
        return {"failures": failures}

    output.say(f"Fetching {len(rows)} public image(s) into {images_dir} ({workers} at once) ...")

    def fetch_one(row: dict, client: httpx.Client) -> tuple[str, Optional[tuple[str, str]]]:
        """Brings one file, in a thread of its own.

        It only touches its own destination and cache entry.

        Args:
            row: Its row of media.csv.
            client: The shared HTTP client.

        Returns:
            ``downloaded``, ``copied``, ``cached``, ``skipped`` or ``failed``, and the (fileName, reason) of a failure.
        """
        file_path = row.get(FILE_PATH_COLUMN)
        file_name = row.get(FILE_NAME_COLUMN) or row.get(MEDIA_ID_COLUMN)
        if not file_path or not file_name:
            return "failed", (file_name or row.get(MEDIA_ID_COLUMN) or "?", "media.csv row has no filePath/fileName")
        # media.csv may come from anywhere: its names must not lead out of the folders they are joined to.
        if file_name != Path(file_name).name or file_name == "..":
            output.say(f"  [red]✘  {file_name}: not a file name[/red]")
            return "failed", (file_name, "fileName is a path, not a file name")

        bucket = _image_bucket(file_name)
        bucket_dir = images_dir / bucket
        bucket_dir.mkdir(exist_ok=True)
        destination = bucket_dir / file_name
        if destination.exists():
            return "skipped", None

        cache_destination = None
        if cache_dir is not None:
            cache_bucket_dir = cache_dir / bucket
            cache_bucket_dir.mkdir(parents=True, exist_ok=True)
            cache_destination = cache_bucket_dir / file_name
            if cache_destination.is_file():
                _link_or_copy(cache_destination, destination)
                return "cached", None

        # Absent a cache, fetched straight into `destination`; with one,
        # fetched into the cache first so it's there for the next repo
        # too, then hardlinked (see _link_or_copy) into `destination`
        # just like a cache hit above would have.
        fetch_destination = cache_destination or destination

        if file_path.startswith("http://") or file_path.startswith("https://"):
            try:
                for attempt in retrying(retry_attempts, retry_wait_seconds, retry_on=httpx.HTTPError):
                    with attempt:
                        response = client.get(file_path)
                        response.raise_for_status()
            except httpx.HTTPError as exc:
                output.say(f"  [red]✘  Could not download {file_name}: {exc}[/red]")
                return "failed", (file_name, f"could not download {file_path}: {exc}")
            _put_whole(fetch_destination, lambda partial: partial.write_bytes(response.content))
            outcome = "downloaded"
        else:
            source = input_dir / file_path
            if not source.resolve().is_relative_to(input_dir.resolve()):
                output.say(f"  [red]✘  {file_name}: {file_path} is outside the dataset[/red]")
                return "failed", (file_name, f"filePath leads outside the dataset's folder: {file_path}")
            if not source.is_file():
                output.say(f"  [red]✘  {file_name}: local file not found at {source}[/red]")
                return "failed", (file_name, f"local file not found at {source}")
            _put_whole(fetch_destination, lambda partial: shutil.copy2(source, partial))
            outcome = "copied"

        if cache_destination is not None:
            _link_or_copy(fetch_destination, destination)
        return outcome, None

    # Two rows with the same fileName would race on one destination — keep
    # the first, the way the sequential loop's "already exists" skip did.
    unique_rows: list[dict] = []
    seen_names: set[str] = set()
    for row in rows:
        name = row.get(FILE_NAME_COLUMN) or row.get(MEDIA_ID_COLUMN)
        if name:
            if name in seen_names:
                continue
            seen_names.add(name)
        unique_rows.append(row)
    counts = {"downloaded": 0, "copied": 0, "cached": 0, "skipped": len(rows) - len(unique_rows), "failed": 0}
    with httpx.Client(timeout=timeout, limits=httpx.Limits(max_connections=workers)) as client, \
            ThreadPoolExecutor(max_workers=workers, thread_name_prefix="download") as pool:
        for outcome, failure in output.track(
            pool.map(lambda row: fetch_one(row, client), unique_rows), total=len(unique_rows), description="Fetching images",
        ):
            counts[outcome] += 1
            if failure is not None:
                failures.append(failure)
    downloaded, copied, cached, skipped, failed = (counts[k] for k in ("downloaded", "copied", "cached", "skipped", "failed"))

    cache_note = f"{cached} reused from cache, " if cache_dir is not None else ""
    output.say(
        f"[green]✔  Images: {downloaded} downloaded, {copied} copied locally, {cache_note}"
        f"{skipped} already existed, {failed} failed.[/green]"
    )
    return {"failures": failures}


_FIT_SIZE_NOOP_THRESHOLD = 0.9   # skip resizing entirely if already under this fraction of target_bytes
_FIT_SIZE_TARGET_MARGIN = 0.85   # scale for this fraction of target_bytes, not 100% (zip/tables overhead, rounding)


def fit_images_to_size(images_dir: Path, *, target_bytes: int, min_edge: int = 640, quality: int = 85) -> None:
    """Shrinks every image alike, in place, so that together they fit in a size.

    So the archive stays under the cap of one file of Zenodo or B2SHARE. Nothing happens below 90 % of the target. Otherwise one
    scale is worked out beforehand, as the size of a JPEG goes roughly with its pixels, and applied to all, in one pass. No image
    is shrunk below ``min_edge`` on its longest side or enlarged: past that, what is lost in identifying is worth more than the
    bytes, and the check of limits reports it. Videos are left as they are.

    Args:
        images_dir: The images.
        target_bytes: The size to fit in.
        min_edge: Smallest longest side, in pixels.
        quality: Quality of JPEG.
    """
    image_paths = [p for p in images_dir.rglob("*") if p.is_file()] if images_dir.is_dir() else []
    if not image_paths:
        return

    current_size = sum(p.stat().st_size for p in image_paths)
    if current_size <= target_bytes * _FIT_SIZE_NOOP_THRESHOLD:
        return

    scale = min(1.0, (target_bytes * _FIT_SIZE_TARGET_MARGIN / current_size) ** 0.5)
    output.say(
        f"  Images: {current_size / 1024**3:.2f} GiB would exceed the archive's "
        f"{target_bytes / 1024**3:.2f} GiB budget — resizing to ~{scale:.0%} of original "
        f"dimensions (never below {min_edge}px on the longest edge)..."
    )

    resized = skipped = failed = 0
    for image_path in output.track(image_paths, description="Resizing images"):
        try:
            with Image.open(image_path) as img:
                width, height = img.size
                longest_edge = max(width, height)
                target_longest_edge = min(longest_edge, max(min_edge, round(longest_edge * scale)))
                if target_longest_edge == longest_edge:
                    skipped += 1
                    continue
                image_scale = target_longest_edge / longest_edge
                new_size = (max(1, round(width * image_scale)), max(1, round(height * image_scale)))
                save_format = img.format or "JPEG"
                resized_img = img.resize(new_size, Image.Resampling.LANCZOS)
            # img (and its file handle) is closed before writing anything —
            # saved to a fresh temp file, then swapped onto image_path via
            # Path.replace, rather than reopened/overwritten in place: a
            # file that reached here as a hardlink (see
            # download_public_images's own cache_dir, shared across every
            # repo of one session) has its shared inode simply dereferenced
            # by the swap, never mutated — the cache's own copy (and any
            # OTHER repo's still-hardlinked one) stays exactly as it was.
            save_kwargs: dict[str, Any] = {"optimize": True}
            if save_format == "JPEG":
                if resized_img.mode not in ("RGB", "L"):
                    resized_img = resized_img.convert("RGB")
                save_kwargs["quality"] = quality
            tmp_path = image_path.with_name(f"{image_path.name}.tmp")
            resized_img.save(tmp_path, format=save_format, **save_kwargs)
            tmp_path.replace(image_path)
            resized += 1
        except Exception as exc:
            output.say(f"  [red]✘  Could not resize {image_path.name}: {exc}[/red]")
            failed += 1

    new_size_bytes = sum(p.stat().st_size for p in images_dir.rglob("*") if p.is_file())
    output.say(
        f"[green]✔  Images: {resized} resized, {skipped} already small enough, {failed} failed "
        f"— now {new_size_bytes / 1024**3:.2f} GiB.[/green]"
    )


def write_local_zip(
    output_dir: Path, *, images_dirname: str = IMAGES_DIRNAME, zip_filename: str = LOCAL_ZIP_FILENAME,
    embed_images: bool = False,
) -> Path:
    """Zips the Camtrap DP with ``filePath`` relative to the folder of the images.

    Without the images inside, the zip is used beside that folder. With them it holds everything, as Zenodo and B2SHARE need, and
    is ready for GBIF: all within one root folder, and with ``gbifIngestion.observationLevel`` (see ``write_remote_zip``).

    Args:
        output_dir: The folder of the package.
        images_dirname: Folder of the images.
        zip_filename: Name of the zip.
        embed_images: Put the images inside.

    Returns:
        The zip.
    """
    fieldnames, rows = read_csv(output_dir / MEDIA_CSV_FILENAME)
    images_dir = output_dir / images_dirname
    if FILE_PATH_COLUMN in fieldnames and FILE_NAME_COLUMN in fieldnames:
        for row in rows:
            file_name = row.get(FILE_NAME_COLUMN)
            if file_name and (images_dir / _image_bucket(file_name) / file_name).is_file():
                row[FILE_PATH_COLUMN] = f"{images_dirname}/{_image_bucket(file_name)}/{file_name}"

    media_csv_buffer = io.StringIO()
    writer = csv.DictWriter(media_csv_buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

    zip_path = output_dir / zip_filename
    root_dirname = zip_path.stem if embed_images else None
    observation_level = tables.observation_level(*read_csv(output_dir / OBSERVATIONS_CSV_FILENAME)) if embed_images else None

    def arcname(name: str) -> str:
        """The name of a file within the zip.

        Args:
            name: Its name.

        Returns:
            It, under the root folder if there is one.
        """
        return f"{root_dirname}/{name}" if root_dirname else name

    with ZipFile(zip_path, "w") as zf:
        datapackage_path = output_dir / DATAPACKAGE_FILENAME
        if observation_level:
            datapackage = json.loads(datapackage_path.read_text(encoding="utf-8"))
            datapackage.setdefault("gbifIngestion", {})["observationLevel"] = observation_level
            zf.writestr(arcname(DATAPACKAGE_FILENAME), json.dumps(datapackage, indent=2))
        else:
            zf.write(datapackage_path, arcname(DATAPACKAGE_FILENAME))
        deployments_path = output_dir / DEPLOYMENTS_CSV_FILENAME
        if deployments_path.is_file():
            zf.write(deployments_path, arcname(DEPLOYMENTS_CSV_FILENAME))
        zf.writestr(arcname(MEDIA_CSV_FILENAME), media_csv_buffer.getvalue())
        observations_path = output_dir / OBSERVATIONS_CSV_FILENAME
        if observations_path.is_file():
            zf.write(observations_path, arcname(OBSERVATIONS_CSV_FILENAME))
        if embed_images and images_dir.is_dir():
            for image_path in sorted(images_dir.rglob("*")):
                if image_path.is_file():
                    relative = image_path.relative_to(images_dir).as_posix()
                    zf.write(image_path, arcname(f"{images_dirname}/{relative}"))

    note = " (images embedded, GBIF-ready)" if embed_images else ""
    output.say(f"  {zip_filename}: created with filePath relative to {images_dirname}/{note}.")
    return zip_path


def write_remote_zip(output_dir: Path, *, zip_filename: str = REMOTE_ZIP_FILENAME) -> Path:
    """Zips datapackage.json and the tables as they are, with their remote addresses, to be given to GBIF.

    GBIF asks for exactly one root folder in the archive, or it takes the dataset for empty without any error. The datapackage.json
    of the zip gets ``gbifIngestion.observationLevel`` too, without which GBIF keeps only observations of events: it is an extension
    of GBIF, so the file on disk is not changed.

    Args:
        output_dir: The folder of the package.
        zip_filename: Name of the zip.

    Returns:
        The zip.
    """
    zip_path = output_dir / zip_filename
    root_dirname = zip_path.stem
    observation_level = tables.observation_level(*read_csv(output_dir / OBSERVATIONS_CSV_FILENAME))
    with ZipFile(zip_path, "w") as zf:
        for filename in CORE_CAMTRAPDP_FILES:
            source = output_dir / filename
            if not source.is_file():
                continue
            if filename == DATAPACKAGE_FILENAME and observation_level:
                datapackage = json.loads(source.read_text(encoding="utf-8"))
                datapackage.setdefault("gbifIngestion", {})["observationLevel"] = observation_level
                zf.writestr(f"{root_dirname}/{filename}", json.dumps(datapackage, indent=2))
            else:
                zf.write(source, f"{root_dirname}/{filename}")
    output.say(f"  {zip_filename}: created for GBIF registration (media.csv already points to Hugging Face Hub).")
    return zip_path


def find_camtrap_dp_root(extract_dir: Path) -> Path:
    """The folder with datapackage.json in an extracted archive: its root, or the only folder in it.

    Args:
        extract_dir: Where it was extracted.

    Returns:
        The folder.

    Raises:
        InvalidProduct: it is in neither.
    """
    if (extract_dir / DATAPACKAGE_FILENAME).is_file():
        return extract_dir
    subdirs = [p for p in extract_dir.iterdir() if p.is_dir()]
    if len(subdirs) == 1 and (subdirs[0] / DATAPACKAGE_FILENAME).is_file():
        return subdirs[0]
    raise InvalidProduct(
        f"Could not find {DATAPACKAGE_FILENAME} directly in the archive, nor inside a single "
        "top-level folder within it."
    )


def cleanup_self_contained_sources(
    output_dir: Path, adapter: product.ProductAdapter, product_meta: dict, zip_filename: str,
) -> None:
    """Removes the loose files a self-contained zip already holds, which may carry old one-time addresses.

    The generated files, the bookkeeping and the zip stay.

    Args:
        output_dir: The folder of the package.
        adapter: The adapter of the type.
        product_meta: The metadata.
        zip_filename: The zip.
    """
    for entry in output_dir.iterdir():
        if entry.name in product.GENERATED_FILENAMES or entry.name in product.BOOKKEEPING_FILENAMES or entry.name == zip_filename:
            continue
        if entry.is_dir():
            shutil.rmtree(entry)
        else:
            entry.unlink()

    output.say(f"  Removed the loose {product_meta['product_type']} files (already bundled inside {zip_filename}).")
