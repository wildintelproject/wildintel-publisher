"""Publishing a product as a dataset of Hugging Face Hub: prepare, upload, tag, release. The product is not obtained
here: it comes from a source, with its metadata.json."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

from wildintel_publisher.modules.hfh.domain.ports import ExportFiles, HFHConfig, HFHService, Hub
from wildintel_publisher.modules.hfh.domain.repository import (
    CHECKSUM_FILENAME,
    CITATION_FILENAME,
    DEFAULT_VERSION,
    KEPT_EXTRA_FILES,
    PLACEHOLDER_REPO_ID,
    README_FILENAME,
    RECORD_FILENAME,
    SYNC_FILENAMES,
    check_repo_id,
    dataset_url,
    with_new_hashes,
)
from wildintel_publisher.modules.products.domain.citation import format_apa_citation
from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP, DEFAULT_IMAGE_TIMEOUT, METADATA_FILENAME, YOLO
from wildintel_publisher.modules.products.domain.ports import CitationTexts, ProductExport
from wildintel_publisher.modules.products.domain.versions import highest_version
from wildintel_publisher.shared.errors import AlreadyPublished, MissingCredentials, NotPrepared, RepositoryError

_T = TypeVar("_T")


class HFHUseCases(HFHService):
    def __init__(
        self, config: HFHConfig, hub: Hub, files: ExportFiles, export: ProductExport,
        tasks: dict[str, dict[str, Any]], say: Callable[[str], None],
    ) -> None:
        self._config, self._hub, self._files, self._export, self._say = config, hub, files, export, say
        # In memory: one process, gone on restart. "output_dir" is what the next repository of a chain reads from.
        self._tasks = tasks
        self._running: set[asyncio.Task] = set()

    # ── the connection ──

    def connection_defaults(self) -> dict:
        return {
            "username": self._config.username(),
            "output_dir": str(self._config.output_dir()),
            "version": DEFAULT_VERSION,
            "timeout": DEFAULT_IMAGE_TIMEOUT,
            "has_token": bool(self._config.environment_token() or self._config.saved_token()),
        }

    def resolve_token(self, token: str | None) -> str:
        resolved = token or self._config.environment_token() or self._config.saved_token()
        if not resolved:
            raise MissingCredentials("Missing HuggingFace Hub token — provide one, or save it in the configuration first.")
        return resolved

    def save_config(self, repo_id: str | None, token: str | None) -> None:
        self._config.save(repo_id.split("/", 1)[0] if repo_id else None, token)

    def test_token(self, token: str, repo_id: str | None = None, version: str | None = None) -> dict:
        """Warns, besides, if that version is already published there: only a heads-up, the upload checks it for real."""
        info = self._hub.whoami(token)
        conflict = bool(repo_id and version and self.tag_exists(repo_id, version, token))
        return {"ok": True, "username": info.get("name"), "version_conflict": conflict}

    def repo_exists(self, repo_id: str, token: str | None) -> bool:
        return self._hub.repo_exists(repo_id, token)

    def list_my_datasets(self, token: str) -> list[dict]:
        info = self._hub.whoami(token)
        owners = [info.get("name"), *(org.get("name") for org in info.get("orgs") or [])]
        datasets = self._hub.datasets_of(token, [owner for owner in owners if owner])
        return sorted(
            (
                {"id": d["id"], "title": d["title"], "version": highest_version(d["tags"]), "published": d["published"]}
                for d in datasets
            ),
            key=lambda d: d["title"].lower(),
        )

    def tag_exists(self, repo_id: str, tag: str, token: str) -> bool:
        return tag in self._hub.tags(repo_id, token)

    # ── the publication ──

    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: CitationTexts, version: str = DEFAULT_VERSION,
        image_timeout: int = DEFAULT_IMAGE_TIMEOUT, overwrite: bool = False, mirror_images: bool = True,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """With `mirror_images` the images are brought into the export and, but for YOLO, a zip with relative paths is
        made; without it ("link") the media references stay as they came. Title, description, version, license, authors and
        homepage come from metadata.json alone; message and repository_code, which no product format has, from `metadata`.

        Raises:
            RuntimeError: no `input_dir` or metadata.json, an output folder with content and no `overwrite`, or a product
            that does not pass its validation.
        """
        if not self._files.is_directory(input_dir):
            raise NotPrepared(
                f"{input_dir} does not exist — generate the package first with 'trapper download' "
                "(or pass --input-dir pointing to where you downloaded it)."
            )
        export = self._export
        export.ensure_output_dir(output_dir, overwrite=overwrite)
        meta = export.metadata(input_dir)
        product_type = meta["product_type"]
        mirror_images = mirror_images or export.always_mirrors(product_type)

        self._say(f"Copying the product from {input_dir} to {output_dir} ...")
        export.copy_product(
            input_dir, output_dir, product_type=product_type, mirror=mirror_images, image_timeout=image_timeout,
            media_dir=media_dir, media_cache_dir=media_cache_dir,
        )
        if product_type == YOLO:
            sharded, limit = export.shard_for_hub(output_dir)
            for split in sharded:
                self._say(
                    f"  {split}: over {limit:,} files in one folder — spread "
                    "over hash-named subfolders (Hugging Face Hub's own per-folder limit)."
                )

        version = meta.get("version") or version
        license_ = meta["license"]
        authors = meta["authors"]
        publisher = meta.get("publisher")
        holders = meta.get("copyright_holders") or []
        released = datetime.now().date().isoformat()

        self.write_readme(
            output_dir, metadata, version, product_type, title=meta["title"], description=meta["description"],
            license_id=license_["id"], authors=authors, date_released=released, mirror_images=mirror_images,
            publisher=publisher, copyright_holders=holders,
        )
        export.write_license(output_dir, product_type, license_)
        export.write_citation(
            output_dir, title=meta["title"], message=metadata.message, authors=authors, contact=meta.get("contact") or [],
            version=version, date_released=released, license_id=license_["id"], repository_code=metadata.repository_code,
            publisher=publisher, copyright_holders=holders,
        )
        # Not for YOLO: its loose files are the whole dataset already, and a zip would double the repository.
        if mirror_images and product_type != YOLO:
            export.bundle_local_zip(input_dir, output_dir, product_type, f"{product_type}-local.zip", embed_images=False)
        export.write_checksums(output_dir)
        self._say(f"[green]✔  HuggingFace Hub export prepared in {output_dir}[/green]")
        return output_dir

    def write_readme(
        self, export_dir: Path, metadata: CitationTexts, version: str, product_type: str, *, title: str, description: str,
        license_id: str, authors: list, date_released: str, mirror_images: bool = True, publisher: dict | None = None,
        copyright_holders: list[str] | None = None,
    ) -> Path:
        """The body shared by the repositories for a type, with HFH's own format and location parts. In the APA citation the
        contributor with role "publisher", if any, takes the place of "Hugging Face", and rights holders get a © notice."""
        return self._export.write_readme(export_dir, product_type, {
            "dataset_name": title, "version": version, "description": description,
            "repo_id": PLACEHOLDER_REPO_ID, "license_id": license_id, "repository_code": metadata.repository_code,
            "mirror_images": mirror_images, "record_noun": "export",
            "format_template": f"hfh/_readme-format-{product_type}.md.j2",
            "location_template": "hfh/_readme-location.md.j2",
            "apa_citation": format_apa_citation(
                authors=authors, title=title, version=version, date_released=date_released,
                publisher=(publisher or {}).get("name") or "Hugging Face", url=dataset_url(PLACEHOLDER_REPO_ID),
                copyright_holders=copyright_holders,
            ),
        })

    def upload(self, output_dir: Path, *, repo_id: str, token: str, private: bool = True, mirror_images: bool = True) -> str:
        """Everything but metadata.json and the record, which are bookkeeping. Not tagged yet, so that DOIs of other
        repositories can be written in first; calling it again after that is safe (a new commit).

        README.md and CITATION.cff get the real repo_id first. With `mirror_images` the media references point to the Hub
        and metadata.json's homepage is the repository. A Camtrap DP always gets camtrapdp-remote.zip, with media.csv as it
        is then: the address of that zip (what GBIF downloads) is permanent in either mode.

        Raises:
            RuntimeError: bad repo_id or token, a version already published, or a failed creation or upload.
        """
        check_repo_id(repo_id)
        try:
            self._hub.whoami(token)
        except Exception as exc:
            raise RepositoryError(f"Invalid or unauthorized HuggingFace Hub token: {exc}") from exc

        export = self._export
        meta = export.metadata(output_dir)
        product_type = meta["product_type"]
        mirror_images = mirror_images or export.always_mirrors(product_type)
        version = meta.get("version") or DEFAULT_VERSION

        if not self._hub.repo_exists(repo_id, token):
            self._say(f"Repository {repo_id} does not exist — creating it ({'private' if private else 'public'})...")
            try:
                self._hub.create_repo(repo_id, token, private=private)
            except Exception as exc:
                raise RepositoryError(f"Could not create repository {repo_id}: {exc}") from exc
        elif self.tag_exists(repo_id, version, token):
            # Before spending bandwidth; the check that cannot be raced is the one when tagging.
            raise AlreadyPublished(
                f"Version '{version}' has already been published to {repo_id} (a tag with that name "
                "already exists) — bump metadata.json's version before publishing again."
            )

        url = dataset_url(repo_id)
        self._files.set_repo_id_in_readme(output_dir / README_FILENAME, PLACEHOLDER_REPO_ID, repo_id)
        self._files.set_url_in_citation(output_dir / CITATION_FILENAME, url)
        if mirror_images:
            rewritten = export.link_media_to_hub(output_dir, product_type, repo_id)
            self._say(f"  {rewritten} media reference(s) now pointing to HuggingFace Hub.")
            export.write_homepage(output_dir, url)
        if product_type == CAMTRAPDP:
            export.write_remote_zip(output_dir)
        export.write_checksums(output_dir)

        self._say(f"Uploading {output_dir} to {repo_id} ...")
        try:
            self._hub.upload_export(
                output_dir, repo_id, token, message=f"Publish version {version} via wildintel-publisher",
                ignore=[METADATA_FILENAME, RECORD_FILENAME],
            )
        except Exception as exc:
            raise RepositoryError(f"Could not upload the export to {repo_id}: {exc}") from exc

        self._files.write_record(
            output_dir, RECORD_FILENAME, {"repo_id": repo_id, "version": version, "repo_url": url, "tagged": False},
        )
        self._say(f"[green]✔  Uploaded to {url} (not tagged yet — see 'hfh release').[/green]")
        return url

    def tag_release(self, *, repo_id: str, token: str, version: str) -> str:
        self._hub.create_tag(repo_id, version, token)
        self._say(f"  Tagged {repo_id} as '{version}'.")
        url = dataset_url(repo_id)
        self._say(f"[green]✔  Published at {url}[/green]")
        return url

    def release(self, *, repo_id: str, token: str, dry_run: bool = False, verify_only: bool = False) -> bool:
        """`dry_run` only reports; `verify_only` changes nothing either but raises RuntimeError if it is not public."""
        if not self._hub.is_private(repo_id, token):
            self._say(f"Repository {repo_id} is already public.")
        elif dry_run or verify_only:
            self._say(f"[yellow]Repository {repo_id} is still private.[/yellow]")
        else:
            self._say(f"Making repository {repo_id} public ...")
            self._hub.make_public(repo_id, token)

        url = dataset_url(repo_id)
        accessible = self._hub.is_reachable(url) and self._hub.is_reachable(f"{url}/tree/main")
        if verify_only and not accessible:
            raise RepositoryError(f"{repo_id} is not publicly accessible yet ({url}).")
        if accessible:
            self._say(f"[green]✔  {repo_id} is publicly accessible without a token: {url}[/green]")
        else:
            self._say(f"[red]✘  {repo_id} is not publicly accessible yet.[/red]")
        return accessible

    # ── after publishing ──

    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """What the user's output folder gets; LICENSE, images/ and the zips stay in the build folder."""
        self._export.copy_core(output_dir, target_dir, self._export.metadata(output_dir)["product_type"])
        self._files.copy_present(KEPT_EXTRA_FILES, output_dir, target_dir)
        return target_dir

    def download_repo(self, *, repo_id: str, token: str, target_dir: Path) -> Path:
        self._hub.snapshot(repo_id, token, target_dir)
        return target_dir

    def sync_in_repo(self, *, repo_id: str, token: str, commit_message: str, edit: Callable[[Path], Optional[_T]]) -> Optional[_T]:
        """Downloads CITATION.cff, README.md and checksums to a scratch folder, lets `edit` rewrite them and uploads them
        back, so it works from any computer. `edit` returns something truthy if it changed anything; otherwise nothing is
        uploaded. The repository's checksums are kept, replacing only the lines of the changed files.

        Raises:
            RuntimeError: the repository has no CITATION.cff.
        """
        with self._files.scratch_folder("hfh-sync-") as folder:
            for name in SYNC_FILENAMES:
                self._hub.download_file(repo_id, token, name, folder)
            if not self._files.is_file(folder / CITATION_FILENAME):
                raise NotPrepared(f"{repo_id} has no CITATION.cff — publish the dataset there first.")
            sums = folder / CHECKSUM_FILENAME
            repo_sums = self._files.lines(sums)

            result = edit(folder)
            if not result:
                return result

            if repo_sums is not None:
                hashes = {
                    name: self._export.sha256(folder / name)
                    for name in (CITATION_FILENAME, README_FILENAME) if self._files.is_file(folder / name)
                }
                self._files.write_lines(sums, with_new_hashes(repo_sums, hashes))
            else:
                self._files.delete(sums)  # the repository had none: none is made up from two files

            for name in SYNC_FILENAMES:
                if self._files.is_file(folder / name):
                    self._hub.upload_file(repo_id, token, name, folder / name, commit_message)
            return result

    # ── in the background ──

    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, repo_id: str, private: bool, token: str,
        mirror_images: bool = True, output_mode: str = "prepared",
    ) -> str:
        """Everything is built in a scratch folder, gone at the end; `output_dir` only gets what `copy_prepared_output`
        gives. In the final status "output_dir" is that folder, or `input_dir` when `output_mode` is "passthrough"."""
        output_dir = output_dir or self._config.output_dir()
        task_id = str(uuid.uuid4())
        self._tasks[task_id] = {"status": "running", "stage": "preparing", "repo_url": None, "output_dir": None, "error": None}
        texts = self._config.citation_texts()

        async def _run() -> None:
            try:
                with self._files.scratch_folder("hfh-build-") as build_dir:
                    await asyncio.to_thread(
                        self.prepare, input_dir=input_dir, output_dir=build_dir, metadata=texts, version=version,
                        image_timeout=timeout, overwrite=True, mirror_images=mirror_images,
                    )
                    self._tasks[task_id]["stage"] = "uploading"
                    url = await asyncio.to_thread(
                        self.upload, build_dir, repo_id=repo_id, token=token, private=private, mirror_images=mirror_images,
                    )
                    self._tasks[task_id]["stage"] = "releasing"
                    # The version in metadata.json wins over the one asked for, as in the upload.
                    meta = await asyncio.to_thread(self._export.metadata, build_dir)
                    await asyncio.to_thread(
                        self.tag_release, repo_id=repo_id, token=token, version=meta.get("version") or version,
                    )
                    await asyncio.to_thread(self.release, repo_id=repo_id, token=token, dry_run=False, verify_only=False)
                    await asyncio.to_thread(self.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)
                    self._tasks[task_id] = {
                        "status": "done", "stage": "done", "repo_url": url,
                        "output_dir": str(input_dir if output_mode == "passthrough" else output_dir), "error": None,
                    }
            except Exception as exc:
                self._tasks[task_id] = {
                    "status": "error", "stage": self._tasks[task_id]["stage"],
                    "repo_url": None, "output_dir": None, "error": str(exc),
                }

        task = asyncio.create_task(_run())
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        return task_id

    def publish_status(self, task_id: str) -> dict[str, Any] | None:
        return self._tasks.get(task_id)
