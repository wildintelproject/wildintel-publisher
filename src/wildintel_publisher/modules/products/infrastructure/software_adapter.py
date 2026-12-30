"""The adapter of a software application: what a ``git clone`` left, without ``.git``. See ``ProductAdapter``.

There is no layout to expect, so a CITATION.cff at the root is required, and is all the metadata is read from.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import zipfile
from fnmatch import fnmatch
from html import escape
from pathlib import Path
from typing import Callable, Optional

import yaml

from wildintel_publisher.shared import output
from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.orcid import normalize_orcid
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.modules.products.infrastructure import product, software_manifest
from wildintel_publisher.modules.products.infrastructure.card_yaml import load_card_yaml
from wildintel_publisher.shared.errors import InvalidProduct, NotPrepared
from wildintel_publisher.shared.urls import has_credentials, public_url


GIT_DIRNAME = ".git"
CITATION_CFF_FILENAME = "CITATION.cff"


def _refuse_credentials(input_dir: Path) -> None:
    """The files the metadata is read from are published: none may hold the token of an address.

    Args:
        input_dir: The source.

    Raises:
        InvalidProduct: one does.
    """
    for name in (CITATION_CFF_FILENAME, software_manifest.SOFTWARE_YAML_FILENAME, software_manifest.CODEMETA_FILENAME):
        path = input_dir / name
        if path.is_file() and has_credentials(path.read_text(encoding="utf-8", errors="replace")):
            raise InvalidProduct(
                f"{name} has an address with a user or a token in it (https://…@…), which would be published: take it out, "
                "and revoke the token.",
            )


def _is_address(url: str) -> bool:
    """Whether a remote is an address others can reach, not a folder of this computer.

    Args:
        url: The remote.

    Returns:
        True for http, https, ssh and git addresses, and ``user@host:path``.

    Examples:
        >>> _is_address("https://github.com/o/r.git"), _is_address("git@github.com:o/r.git"), _is_address("/home/me/r.git")
        (True, True, False)
        >>> _is_address("file:///home/me/r.git"), _is_address("../r"), _is_address("C:/repos/r")
        (False, False, False)
    """
    return re.match(r"(?i)(https?|ssh|git)://|[\w.-]+@[\w.-]+:", url) is not None


def _git_remote_url(input_dir: Path) -> str | None:
    """The address of the ``origin`` of a clone, without credentials.

    Args:
        input_dir: The clone.

    Returns:
        It, or None.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(input_dir), "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=10, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    url = public_url(result.stdout.strip())
    return url if _is_address(url) else None


def _has_tag(input_dir: Path, version: str) -> bool:
    """Whether a clone has the tag of a version, as ``1.2.0`` or ``v1.2.0``; nothing is moved.

    Args:
        input_dir: The clone.
        version: The version of ``CITATION.cff``.

    Returns:
        Whether a tag is there.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(input_dir), "tag", "--list", version, f"v{version}"], capture_output=True, text=True, timeout=10, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(result.stdout.strip())


# What a folder with no git history never publishes: files that usually hold a password or a key.
_SECRET_NAMES = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", ".netrc",
                 ".git-credentials", ".npmrc", ".pypirc")
_SECRET_EXAMPLES = (".example", ".sample", ".template")


def _holds_secrets(name: str) -> bool:
    """Whether a file or folder is named as those that usually hold a secret.

    Args:
        name: Its name.

    Returns:
        True when so.

    Examples:
        >>> _holds_secrets(".env"), _holds_secrets(".env.example"), _holds_secrets("main.py")
        (True, False, False)
    """
    return any(fnmatch(name, pattern) for pattern in _SECRET_NAMES) and not name.endswith(_SECRET_EXAMPLES)


def _has_history(input_dir: Path) -> bool:
    """Whether a source has git history: a clone (.git/HEAD), or a worktree or submodule (a .git file).

    Args:
        input_dir: The source.

    Returns:
        True when so; an empty .git folder has no history to ask.
    """
    git = input_dir / GIT_DIRNAME
    return git.is_file() or (git / "HEAD").exists()


def _tracked_files(input_dir: Path) -> set[str]:
    """The files git follows in a clone, those of its submodules too.

    Args:
        input_dir: The clone.

    Returns:
        Their paths from the root.

    Raises:
        InvalidProduct: git can't tell, so nothing can be said to be safe to publish.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(input_dir), "ls-files", "-z", "--recurse-submodules"], capture_output=True, check=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise InvalidProduct(f"git can't list the files of {input_dir}: {exc}") from exc
    return {os.fsdecode(name) for name in result.stdout.split(b"\0") if name}


def published_files(input_dir: Path) -> list[Path]:
    """The files of a software application that are published.

    From a source with git history, those git follows: what is ignored or was never added stays here. From one without it, all of
    them but those that usually hold a secret. A link is followed, so it may only point at a file that is published too.

    Args:
        input_dir: The source.

    Returns:
        The files, sorted.

    Raises:
        InvalidProduct: a link points at something that is not published, or git can't list the files.
    """
    tracked = _tracked_files(input_dir) if _has_history(input_dir) else None
    # A metadata.json of the project is renamed aside before publishing, so git does not know it under that name.
    renamed = tracked is not None and product.METADATA_FILENAME in tracked
    found: list[Path] = []
    links: list[Path] = []
    left_out: list[str] = []
    for folder, folders, names in os.walk(input_dir):
        folders[:] = [name for name in folders if name != GIT_DIRNAME]
        for name in [*names, *(name for name in folders if (Path(folder) / name).is_symlink())]:
            path = Path(folder) / name
            relative = path.relative_to(input_dir).as_posix()
            if relative in (GIT_DIRNAME, product.METADATA_FILENAME):
                continue
            if tracked is not None:
                publish = relative in tracked or (renamed and re.fullmatch(r"SOURCE_(\d+_)?metadata\.json", relative) is not None)
            else:
                publish = not any(_holds_secrets(part) for part in path.relative_to(input_dir).parts)
            if not publish:
                left_out.append(relative)
            elif path.is_symlink():
                links.append(path)
            elif path.is_file():
                found.append(path)
    root = input_dir.resolve()
    real = {path.resolve() for path in found}
    for link in links:
        target = link.resolve()
        inside = {file for file in real if file == target or file.is_relative_to(target)} if target.is_relative_to(root) else set()
        if not inside or (target.is_dir() and target in (root, *link.parent.resolve().parents, link.parent.resolve())):
            raise InvalidProduct(
                f"{link.relative_to(input_dir)} is a link to something that is not published: put the file itself there.",
            )
        if target.is_file():
            found.append(link)
        else:
            found.extend(link / file.relative_to(target) for file in inside)
    if left_out:
        shown = ", ".join(sorted(left_out)[:10]) + ("…" if len(left_out) > 10 else "")
        output.say(f"[yellow]⚠[/yellow] Not published ({len(left_out)}): {shown}")
    return sorted(found)


# The checks the source step of a software application offers.
# {id: (label, what it looks over, how failures are counted, how strict it is by default)}
SOURCE_CHECKS: dict[str, tuple[str, str, tuple[str, str], str]] = {
    "release_tag": (
        "The version has a git tag", "A source taken from git is published only at the tag of its version (1.2.0 or v1.2.0). A folder or a zip with no git history has no tag: its snapshot is taken as the version",
        ("version", "versions"), "must",
    ),
    "license_file": (
        "The code has a LICENSE file", "The record says the license of the code; the text of it should travel with the code",
        ("file", "files"), "warn",
    ),
    "repository_code": (
        "CITATION.cff says where the repository is", "Without repository-code the record cannot link to the code, and its documentation link is not fixed to a version",
        ("key", "keys"), "warn",
    ),
}


def _parse_citation_cff(path: Path) -> dict:
    """Reads the metadata of a CITATION.cff.

    Args:
        path: The file.

    Returns:
        Title, description, version, licence (the first), authors (a person or an entity) and homepage; empty if it can't be read.
    """
    try:
        data = load_card_yaml(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise InvalidProduct(f"{path.name} is not UTF-8: save it with that encoding.") from exc
    except (OSError, yaml.YAMLError):
        return {}
    if not isinstance(data, dict):
        return {}

    license_value = data.get("license")
    if isinstance(license_value, list):
        license_value = license_value[0] if license_value else None
    license_info = None
    if isinstance(license_value, str) and license_value.strip():
        license_info = {"id": license_value.strip(), "name": license_value.strip(), "url": ""}

    authors = []
    for entry in data.get("authors") or []:
        if not isinstance(entry, dict):
            continue
        name: str | None
        if entry.get("given-names") or entry.get("family-names"):
            name = " ".join(part for part in (entry.get("given-names"), entry.get("family-names")) if part)
        else:
            name = entry.get("name")
        if name:
            author = {"name": name, "affiliation": entry.get("affiliation") or ""}
            try:
                if entry.get("orcid"):
                    author["orcid"] = normalize_orcid(str(entry["orcid"]))
            except ValueError:
                pass  # an ORCID that is not one is left out: the author stays
            authors.append(author)

    return {
        "title": data.get("title"),
        "description": data.get("abstract"),
        "version": data.get("version"),
        "license": license_info,
        "authors": authors,
        "homepage": data.get("repository-code") or data.get("url"),
        "repository_code": data.get("repository-code"),
        **software_manifest.citation_extras(data),
    }


class SoftwareAdapter(ProductAdapter):
    """``ProductAdapter`` of a software application."""
    product_type = product.SOFTWARE
    always_mirror = False

    def __init__(self, checkout_tag: Callable[[Path, str], Optional[str]], refuse_uncommitted: Callable[[Path, str], None] = lambda *_: None) -> None:
        # Moves a clone to the tag of a version, if there is one: git, which `sources` knows.
        """Sets up the adapter.

        Args:
            checkout_tag: Moves a clone to the tag of a version; gives the tag, or None.
            refuse_uncommitted: Raises if a clone has changes that are not in the commit of the tag.
        """
        self._checkout_tag, self._refuse_uncommitted = checkout_tag, refuse_uncommitted

    def _as_committed(self, input_dir: Path) -> None:
        """A source published under a tag may have been edited since its metadata was generated: asked again before packaging.

        Args:
            input_dir: The source.
        """
        try:
            tag = product.read_metadata_json(input_dir).get("release_tag")
        except (InvalidProduct, NotPrepared):
            return
        if tag and (input_dir / GIT_DIRNAME).exists():
            self._refuse_uncommitted(input_dir, tag)

    def validate(self, input_dir: Path) -> None:
        """See ``ProductAdapter.validate``."""
        if not (input_dir / CITATION_CFF_FILENAME).is_file():
            raise InvalidProduct(
                f"{input_dir} has no {CITATION_CFF_FILENAME} — a software application product must "
                "provide one at its repository root (see https://citation-file-format.github.io/), "
                "used as the source of its title/description/version/license/authors."
            )

    def extract_metadata(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.extract_metadata``.

        What CITATION.cff lacks is left None or empty; without a homepage there, that of the git remote is taken.
        """
        _refuse_credentials(input_dir)
        cff = _parse_citation_cff(input_dir / CITATION_CFF_FILENAME)
        # What no file says is None or empty, as the other adapters leave it.
        metadata = {
            "title": None, "description": None, "version": None, "license": None, "authors": [], "homepage": None,
            **software_manifest.merge(cff, software_manifest.read_codemeta(input_dir), software_manifest.read_manifest(input_dir)),
        }
        remote = _git_remote_url(input_dir)
        if not metadata.get("homepage"):
            metadata["homepage"] = remote
        if not metadata.get("repository_code") and remote and remote.startswith("http"):
            metadata["repository_code"] = remote
        return metadata

    def source_checks(self) -> list[dict]:
        """See ``ProductAdapter.source_checks``."""
        return [
            {"id": check, "label": label, "description": description, "unit": {"one": unit[0], "many": unit[1]}, "default": default}
            for check, (label, description, unit, default) in SOURCE_CHECKS.items()
        ]

    def run_source_checks(self, input_dir: Path, checks: list[str]) -> list[dict]:
        """See ``ProductAdapter.run_source_checks``: the folder is read, and no tag is checked out."""
        self.validate(input_dir)
        cff = _parse_citation_cff(input_dir / CITATION_CFF_FILENAME)
        version = str(cff.get("version") or "")
        failures: dict[str, list[str]] = {
            # Only a source with git history has tags to look for; the snapshot of one without is the version.
            "release_tag": [f"{version} (looked for {version} and v{version})"]
            if version and _has_history(input_dir) and not _has_tag(input_dir, version) else [],
            "license_file": [] if any(p.is_file() and p.name.upper().split(".")[0] in ("LICENSE", "LICENCE", "COPYING") for p in input_dir.iterdir())
            else ["LICENSE"],
            "repository_code": [] if cff.get("repository_code") else ["repository-code"],
        }
        results = []
        for check in checks:
            if check not in SOURCE_CHECKS:
                continue
            label, _, unit, _ = SOURCE_CHECKS[check]
            found = failures[check]
            results.append({
                "check": check, "label": label, "ok": not found, "total": len(found), "failures": found, "truncated": False,
                "message": "Passed." if not found else f"{len(found)} {unit[0] if len(found) == 1 else unit[1]} fail it.",
                "failure_message": "What fails it.",
            })
        return results

    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """See ``ProductAdapter.checkout_release``."""
        if not version:
            return None
        tag = self._checkout_tag(input_dir, version)
        if tag:
            output.say(f"[green]✓[/green] Checked out tag {tag!r} (CITATION.cff version {version!r}).")
        else:
            output.say(
                f"[yellow]⚠[/yellow] No git tag matches version {version!r} — using the default "
                "branch's latest commit."
            )
        return tag

    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> None:
        # image_timeout, media_dir and media_cache_dir accepted for interface
        # parity with the other adapters but unused — a software application
        # has no images to download.
        """See ``ProductAdapter.prepare``.

        In link mode no source is copied: the generated files cite the repository. A file of the project with the name of a generated
        one is kept as ``SOURCE_<name>``.
        """
        if not mirror:
            # "Link" mode: no source copied — prepare_<repo>_export's own
            # generated README.md/CITATION.cff (written afterwards, on top
            # of this method's output) cite the repository directly via
            # metadata.json's homepage instead (see zenodo.py/b2share.py's
            # write_readme), rather than pointing at a copy that doesn't
            # exist here.
            return
        self._as_committed(input_dir)
        for source in published_files(input_dir):
            relative = source.relative_to(input_dir)
            # The repo's own README.md/LICENSE/CITATION.cff would otherwise be silently overwritten by the generated ones of
            # prepare_<repo>_export: the project's copy is kept under a SOURCE_ prefix instead.
            top = relative.parts[0]
            if top in product.GENERATED_FILENAMES:
                top = f"SOURCE_{top}"
                while (input_dir / top).exists():
                    top = f"SOURCE_{top}"
            destination = output_dir.joinpath(top, *relative.parts[1:])
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """See ``ProductAdapter.anonymize_coordinates``."""
        pass  # a software application has no GPS coordinates of its own

    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """See ``ProductAdapter.randomize_media_ids``."""
        pass  # a software application has no mediaID of its own

    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """See ``ProductAdapter.extract_core_files``.

        From a self-contained export they are taken out of its zip.
        """
        target_dir.mkdir(parents=True, exist_ok=True)
        loose_files = [
            p for p in output_dir.iterdir()
            # A record file left there is not the project: taking it for it would leave the zip, with the code, unopened.
            if p.name not in product.GENERATED_FILENAMES | product.RECORD_FILENAMES and p.suffix != ".zip"
        ]
        if loose_files:
            for entry in loose_files:
                destination = target_dir / entry.name
                if entry.is_dir():
                    shutil.copytree(entry, destination, dirs_exist_ok=True)
                else:
                    shutil.copy2(entry, destination)
            return

        # --self-contained mode already bundled everything into a zip and
        # removed the loose copies (see common.cleanup_self_contained_sources)
        # — pull them back out of that zip instead, same fallback
        # yolo_adapter.YoloAdapter.extract_core_files uses.
        zip_path = next(output_dir.glob("*.zip"), None)
        if zip_path is None:
            return
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                if name.endswith("/"):
                    continue
                destination = member_path(target_dir, name)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(zf.read(name))

    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """See ``ProductAdapter.link_media_to_hfh``."""
        return 0  # no media of any kind to rewrite — a software product is never linked to HFH

    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """See ``ProductAdapter.bundle_local_zip``.

        The files of ``published_files`` are zipped, so they keep their names.
        """
        self._as_committed(input_dir)
        files = published_files(input_dir)  # before the zip is made: a refused source leaves none
        with zipfile.ZipFile(zip_path, "w") as zf:
            for path in files:
                zf.write(path, path.relative_to(input_dir).as_posix())

    def record_summary(self, output_dir: Path) -> str:
        """See ``ProductAdapter.record_summary``: what it needs, how to install it and what the record holds, as HTML.

        The page of a record shows this when its README does not render. Only what ``software.yaml``, CITATION.cff or codemeta.json
        said is here.
        """
        try:
            data = product.read_metadata_json(output_dir)
        except (InvalidProduct, NotPrepared):
            return ""
        html = escape
        parts = []
        needs = [
            ("Programming language", data.get("programming_languages")), ("Runtime", data.get("runtime_platform")),
            ("Operating systems", data.get("operating_systems")), ("Requirements", data.get("requirements")),
            ("Hardware", data.get("hardware")),
        ]
        items = "".join(f"<li><strong>{label}:</strong> {html(', '.join(values))}</li>" for label, values in needs if values)
        if items:
            parts.append(f"<h3>Requirements</h3><ul>{items}</ul>")
        if data.get("installation"):
            parts.append(f"<h3>Installation</h3><pre>{html(data['installation'])}</pre>")
        archive = next((p.name for p in sorted(output_dir.glob("*.zip"))), None)
        held = f"<code>{archive}</code>, the source code of the version without its git history, and " if archive else ""
        parts.append(f"<h3>What this record holds</h3><p>{held}<code>codemeta.json</code> (CodeMeta) and <code>CITATION.cff</code> with its metadata.</p>")
        return "".join(parts)

    def readme_context(self, output_dir: Path) -> dict:
        """See ``ProductAdapter.readme_context``: the technical data and the documents, from metadata.json."""
        try:
            data = product.read_metadata_json(output_dir)
        except (InvalidProduct, NotPrepared):
            data = {}
        return {
            "programming_languages": data.get("programming_languages") or [], "operating_systems": data.get("operating_systems") or [],
            "requirements": data.get("requirements") or [], "documentation_url": data.get("documentation_url"),
            "documentation_files": [software_manifest.CODEMETA_FILENAME],
            "grants": data.get("grants") or [], "issue_tracker": data.get("issue_tracker"),
            "runtime_platform": data.get("runtime_platform") or [], "application_category": data.get("application_category"),
            "release_notes": data.get("release_notes"), "build_instructions": data.get("build_instructions"),
            "continuous_integration": data.get("continuous_integration"), "installation": data.get("installation"),
            "usage": data.get("usage"), "contributing": data.get("contributing"), "hardware": data.get("hardware") or [],
        }

    def write_documentation(self, output_dir: Path, folder: str = "") -> list[str]:
        """See ``ProductAdapter.write_documentation``: the ``codemeta.json``, from metadata.json."""
        target = output_dir / folder if folder else output_dir
        target.mkdir(parents=True, exist_ok=True)
        (target / software_manifest.CODEMETA_FILENAME).write_text(
            software_manifest.build_codemeta(product.read_metadata_json(output_dir)), encoding="utf-8",
        )
        return [software_manifest.CODEMETA_FILENAME]
