"""Publishing a product as a dataset of Hugging Face Hub: prepare, upload, tag, release. The product is not obtained
here: it comes from a source, with its metadata.json."""
from __future__ import annotations

import asyncio
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

from wildintel_publisher.modules.repositories.hfh.domain.ports import ExportFiles, HFHConfig, HFHService, Hub
from wildintel_publisher.modules.repositories.hfh.domain.repository import (
    CHECKSUM_FILENAME,
    CITATION_FILENAME,
    DEFAULT_VERSION,
    KEPT_EXTRA_FILES,
    PLACEHOLDER_REPO_ID,
    README_FILENAME,
    RECORD_FILENAME,
    SYNC_FILENAMES,
    check_repo_id,
    with_new_hashes,
)
from wildintel_publisher.modules.products.domain.citation import citation_message, format_apa_citation
from wildintel_publisher.modules.products.domain.envelope import AI_MODEL, CAMTRAPDP, DEFAULT_IMAGE_TIMEOUT, DOCUMENTATION_DIRNAME, HUB_VIEWER_FILENAME, IMAGE_GALLERY, METADATA_FILENAME, YOLO
from wildintel_publisher.modules.products.domain.hub import DATASET, MODEL, hub_kind, hub_url
from wildintel_publisher.modules.products.domain.ports import CitationTexts, ProductExport
from wildintel_publisher.modules.products.domain.versions import highest_version
from wildintel_publisher.shared.errors import AlreadyPublished, MissingCredentials, NotPrepared, RepositoryError
from wildintel_publisher.shared import background

_T = TypeVar("_T")


class HFHUseCases(HFHService):
    """The use cases of the publication on Hugging Face Hub, over its ports: ``HFHService``."""
    def __init__(
        self, config: HFHConfig, hub: Hub, files: ExportFiles, export: ProductExport,
        tasks: dict[str, dict[str, Any]], say: Callable[[str], None],
    ) -> None:
        """Builds the use cases.

        Args:
            config: The settings and the environment.
            hub: Hugging Face Hub.
            files: The files of an export.
            export: What builds the export of a product.
            tasks: Where the status of the publications is kept: in memory, so gone on restart.
            say: Tells the person what is being done.
        """
        self._config, self._hub, self._files, self._export, self._say = config, hub, files, export, say
        # In memory: one process, gone on restart. "output_dir" is what the next repository of a chain reads from.
        self._tasks = tasks
        self._running: set[threading.Thread] = set()

    # ── the connection ──

    def connection_defaults(self) -> dict:
        """See ``HFHService.connection_defaults``."""
        return {
            "username": self._config.username(),
            "output_dir": str(self._config.output_dir()),
            "version": DEFAULT_VERSION,
            "timeout": DEFAULT_IMAGE_TIMEOUT,
            "has_token": bool(self._config.environment_token() or self._config.saved_token()),
        }

    def resolve_token(self, token: str | None) -> str:
        """See ``HFHService.resolve_token``."""
        resolved = token or self._config.environment_token() or self._config.saved_token()
        if not resolved:
            raise MissingCredentials("Missing HuggingFace Hub token — provide one, or save it in the configuration first.")
        return resolved

    def save_config(self, repo_id: str | None, token: str | None) -> None:
        """See ``HFHService.save_config``."""
        self._config.save(repo_id.split("/", 1)[0] if repo_id else None, token)

    def test_token(
        self, token: str, repo_id: str | None = None, version: str | None = None, product_type: str | None = None,
    ) -> dict:
        """See ``HFHService.test_token``."""
        info = self._hub.whoami(token)
        conflict = bool(repo_id and version and self.tag_exists(repo_id, version, token, product_type))
        return {"ok": True, "username": info.get("name"), "version_conflict": conflict}

    def repo_exists(self, repo_id: str, token: str | None, product_type: str | None = None) -> bool:
        """See ``HFHService.repo_exists``."""
        return self._hub.repo_exists(repo_id, token, hub_kind(product_type))

    def list_my_datasets(self, token: str, product_type: str | None = None) -> list[dict]:
        """See ``HFHService.list_my_datasets``."""
        info = self._hub.whoami(token)
        owners = [info.get("name"), *(org.get("name") for org in info.get("orgs") or [])]
        datasets = self._hub.datasets_of(token, [owner for owner in owners if owner], hub_kind(product_type))
        return sorted(
            (
                {"id": d["id"], "title": d["title"], "version": highest_version(d["tags"]), "published": d["published"]}
                for d in datasets
            ),
            key=lambda d: d["title"].lower(),
        )

    def tag_exists(self, repo_id: str, tag: str, token: str, product_type: str | None = None) -> bool:
        """See ``HFHService.tag_exists``."""
        return tag in self._hub.tags(repo_id, token, hub_kind(product_type))

    # ── the publication ──

    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: CitationTexts, version: str = DEFAULT_VERSION,
        image_timeout: int = DEFAULT_IMAGE_TIMEOUT, overwrite: bool = False, mirror_images: bool = True,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """See ``HFHService.prepare``."""
        if not self._files.is_directory(input_dir):
            raise NotPrepared(
                f"{input_dir} does not exist — generate the package first with 'trapper download' "
                "(or pass --input-dir pointing to where you downloaded it)."
            )
        export = self._export
        meta = export.metadata(input_dir)
        export.ensure_output_dir(output_dir, overwrite=overwrite, source=input_dir, media_dir=media_dir)
        product_type = meta["product_type"]
        mirror_images = mirror_images or export.always_mirrors(product_type)

        self._say(f"Copying the product from {input_dir} to {output_dir} ...")
        export.copy_product(
            input_dir, output_dir, product_type=product_type, mirror=mirror_images, image_timeout=image_timeout,
            media_dir=media_dir, media_cache_dir=media_cache_dir,
        )
        if product_type in (YOLO, IMAGE_GALLERY):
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
            output_dir, title=meta["title"], message=citation_message(product_type, metadata.message), authors=authors, contact=meta.get("contact") or [],
            version=version, date_released=released, license_id=license_["id"], repository_code=metadata.repository_code,
            publisher=publisher, copyright_holders=holders, keywords=meta.get("keywords"), product_type=product_type,
        )
        # Here folders exist, so the documents go in their own: the README lists them with it.
        for name in export.write_documentation(output_dir, product_type, DOCUMENTATION_DIRNAME):
            self._say(f"  Wrote {DOCUMENTATION_DIRNAME}/{name}")
        # Only for the others: the loose files of these are the whole product already, and a zip would double the repository.
        if mirror_images and product_type not in (YOLO, AI_MODEL, IMAGE_GALLERY):
            export.bundle_local_zip(input_dir, output_dir, product_type, f"{product_type}-local.zip", embed_images=False)
        export.write_checksums(output_dir)
        self._say(f"[green]✔  HuggingFace Hub export prepared in {output_dir}[/green]")
        return output_dir

    def write_readme(
        self, export_dir: Path, metadata: CitationTexts, version: str, product_type: str, *, title: str, description: str,
        license_id: str, authors: list, date_released: str, mirror_images: bool = True, publisher: dict | None = None,
        copyright_holders: list[str] | None = None,
    ) -> Path:
        """See ``HFHService.write_readme``."""
        return self._export.write_readme(export_dir, product_type, {
            "dataset_name": title, "version": version, "description": description,
            "repo_id": PLACEHOLDER_REPO_ID, "license_id": license_id, "repository_code": metadata.repository_code,
            "mirror_images": mirror_images, "record_noun": "export", "documentation_dir": f"{DOCUMENTATION_DIRNAME}/",
            "format_template": f"hfh/_readme-format-{product_type}.md.j2",
            "location_template": "hfh/_readme-location.md.j2",
            "apa_citation": format_apa_citation(
                authors=authors, title=title, version=version, date_released=date_released,
                publisher=(publisher or {}).get("name") or "Hugging Face", url=hub_url(PLACEHOLDER_REPO_ID, hub_kind(product_type)),
                copyright_holders=copyright_holders, product_type=product_type,
            ),
        })

    def upload(self, output_dir: Path, *, repo_id: str, token: str, private: bool = True, mirror_images: bool = True) -> str:
        """See ``HFHService.upload``."""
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
        kind = hub_kind(product_type)

        if not self._hub.repo_exists(repo_id, token, kind):
            self._say(f"Repository {repo_id} does not exist — creating it ({'private' if private else 'public'})...")
            try:
                self._hub.create_repo(repo_id, token, private=private, kind=kind)
            except Exception as exc:
                raise RepositoryError(f"Could not create repository {repo_id}: {exc}") from exc
        elif self.tag_exists(repo_id, version, token, product_type):
            # Before spending bandwidth; the check that cannot be raced is the one when tagging.
            raise AlreadyPublished(
                f"Version '{version}' has already been published to {repo_id} (a tag with that name "
                "already exists) — bump metadata.json's version before publishing again."
            )

        url = hub_url(repo_id, kind)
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
                ignore=[METADATA_FILENAME, HUB_VIEWER_FILENAME, RECORD_FILENAME], kind=kind,
            )
        except Exception as exc:
            raise RepositoryError(f"Could not upload the export to {repo_id}: {exc}") from exc

        self._files.write_record(
            output_dir, RECORD_FILENAME, {"repo_id": repo_id, "version": version, "repo_url": url, "tagged": False},
        )
        self._say(f"[green]✔  Uploaded to {url} (not tagged yet — see 'hfh release').[/green]")
        return url

    def tag_release(self, *, repo_id: str, token: str, version: str, product_type: str | None = None) -> str:
        """See ``HFHService.tag_release``."""
        kind = hub_kind(product_type)
        self._hub.create_tag(repo_id, version, token, kind)
        self._say(f"  Tagged {repo_id} as '{version}'.")
        url = hub_url(repo_id, kind)
        self._say(f"[green]✔  Published at {url}[/green]")
        return url

    def release(
        self, *, repo_id: str, token: str, dry_run: bool = False, verify_only: bool = False, product_type: str | None = None,
    ) -> bool:
        """See ``HFHService.release``."""
        kind = hub_kind(product_type)
        if not self._hub.is_private(repo_id, token, kind):
            self._say(f"Repository {repo_id} is already public.")
        elif dry_run or verify_only:
            self._say(f"[yellow]Repository {repo_id} is still private.[/yellow]")
        else:
            self._say(f"Making repository {repo_id} public ...")
            self._hub.make_public(repo_id, token, kind)

        url = hub_url(repo_id, kind)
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
        """See ``HFHService.copy_prepared_output``."""
        self._export.copy_core(output_dir, target_dir, self._export.metadata(output_dir)["product_type"])
        self._files.copy_present(KEPT_EXTRA_FILES, output_dir, target_dir)
        return target_dir

    def download_repo(self, *, repo_id: str, token: str, target_dir: Path, product_type: str | None = None) -> Path:
        """See ``HFHService.download_repo``."""
        self._hub.snapshot(repo_id, token, target_dir, hub_kind(product_type))
        return target_dir

    def page_of(self, repo_id: str, token: str) -> str:
        """See ``HFHService.page_of``."""
        return hub_url(repo_id, self._kind_of(repo_id, token))

    def _kind_of(self, repo_id: str, token: str) -> str:
        """Whether a published repository is of datasets or of models, when nothing else says.

        Args:
            repo_id: ``user_or_organization/name``.
            token: The Hub token.

        Returns:
            ``model`` if only a model has that name and a citation; ``dataset`` otherwise.

        Raises:
            RepositoryError: A dataset and a model of that name both have one.
        """
        if not self._hub.repo_exists(repo_id, token, MODEL):
            return DATASET
        with self._files.scratch_folder("hfh-kind-") as folder:
            self._hub.download_file(repo_id, token, CITATION_FILENAME, folder, MODEL)
            if not self._files.is_file(folder / CITATION_FILENAME):
                return DATASET
        if self._hub.repo_exists(repo_id, token, DATASET):
            with self._files.scratch_folder("hfh-kind-") as folder:
                self._hub.download_file(repo_id, token, CITATION_FILENAME, folder, DATASET)
                if self._files.is_file(folder / CITATION_FILENAME):
                    raise RepositoryError(
                        f"{repo_id} is both a published dataset and a published model: which one is meant cannot be told."
                    )
        return MODEL

    def sync_in_repo(
        self, *, repo_id: str, token: str, commit_message: str, edit: Callable[[Path], Optional[_T]],
    ) -> Optional[_T]:
        """See ``HFHService.sync_in_repo``."""
        with self._files.scratch_folder("hfh-sync-") as folder:
            kind = self._kind_of(repo_id, token)
            for name in SYNC_FILENAMES:
                self._hub.download_file(repo_id, token, name, folder, kind)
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
                    self._hub.upload_file(repo_id, token, name, folder / name, commit_message, kind)
            return result

    # ── in the background ──

    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, repo_id: str, private: bool, token: str,
        mirror_images: bool = True, output_mode: str = "prepared",
    ) -> str:
        """See ``HFHService.start_publish``."""
        output_dir = output_dir or self._config.output_dir()
        task_id = str(uuid.uuid4())
        self._tasks[task_id] = {"status": "running", "stage": "preparing", "repo_url": None, "output_dir": None, "error": None}
        texts = self._config.citation_texts()

        async def _run() -> None:
            """Runs the publication, leaving how it ends in its status; it raises nothing."""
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
                    product_type = meta.get("product_type")
                    await asyncio.to_thread(
                        self.tag_release, repo_id=repo_id, token=token, version=meta.get("version") or version,
                        product_type=product_type,
                    )
                    await asyncio.to_thread(
                        self.release, repo_id=repo_id, token=token, dry_run=False, verify_only=False, product_type=product_type,
                    )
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

        background.start(_run(), self._running)
        return task_id

    def publish_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``HFHService.publish_status``."""
        return self._tasks.get(task_id)
