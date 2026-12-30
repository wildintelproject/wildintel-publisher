"""Publishing a product on Zenodo, which gives it a permanent DOI: prepare, upload, release."""
from __future__ import annotations

from html import escape
import asyncio
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.products.domain.citation import citation_message, format_apa_citation, format_copyright
from wildintel_publisher.modules.products.domain.envelope import (
    BOOKKEEPING_FILENAMES,
    CAMTRAPDP,
    DEFAULT_IMAGE_TIMEOUT,
    SOFTWARE,
    require_release_tag,
    YOLO,
)
from wildintel_publisher.modules.products.domain.limits import gb_to_bytes
from wildintel_publisher.modules.products.domain.hub import hub_kind, hub_url
from wildintel_publisher.modules.products.domain.ports import ProductExport, RecordFiles
from wildintel_publisher.modules.repositories.zenodo.domain.deposit import (
    CITATION_FILENAME,
    DEFAULT_MAX_ZIP_BYTES,
    DEFAULT_MIN_IMAGE_EDGE,
    DEFAULT_PREVIEW_FILENAME,
    PREVIEW_PICTURE_FILENAME,
    DEFAULT_VERSION,
    ENVIRONMENTS,
    PLACEHOLDER_CITATION_URL,
    PLACEHOLDER_REPO_ID,
    README_FILENAME,
    readme_doi_text,
    RECORD_FILENAME,
    REPOSITORY_CODE,
    SANDBOX_DOI_DESCRIPTION,
    SANDBOX_NOTES,
    base_url,
    build_zenodo_metadata,
    citation_url,
    doi_of_environment,
    deposition_summary,
    extract_reserved_doi,
    is_already_published,
    zip_filename,
)
from wildintel_publisher.modules.repositories.zenodo.domain.ports import (
    RecordLimits,
    ZenodoApi,
    ZenodoConfig,
    ZenodoService,
)
from wildintel_publisher.shared.errors import AlreadyPublished, BadCredentials, InvalidRequest, LimitExceeded, MissingCredentials, NotPrepared, RepositoryError
from wildintel_publisher.shared.environment import Environment
from wildintel_publisher.shared import background


class ZenodoUseCases(ZenodoService):
    """The use cases of the publication on Zenodo, over its ports: ``ZenodoService``."""
    def __init__(
        self, config: ZenodoConfig, api: ZenodoApi, files: RecordFiles, export: ProductExport, hfh: HFHService,
        tasks: dict[str, dict[str, Any]], say: Callable[[str], None],
    ) -> None:
        """Builds the use cases.

        Args:
            config: The settings and the environment.
            api: Zenodo.
            files: The files of a record.
            export: What builds the export of a product.
            hfh: Hugging Face Hub, to write the DOI there.
            tasks: Where the status of the publications is kept: in memory, so gone on restart.
            say: Tells the person what is being done.
        """
        self._config, self._api, self._files, self._export = config, api, files, export
        self._hfh, self._say = hfh, say
        # In memory: one process, gone on restart. "output_dir" is what the next repository of a chain reads from.
        self._tasks = tasks
        self._running: set[threading.Thread] = set()

    # ── the connection ──

    def _token_of(self, environment: str | None) -> str | None:
        """The token there is for an environment, that of the environment variable first.

        Args:
            environment: ``sandbox`` or ``production``.

        Returns:
            It, or None.
        """
        return self._config.environment_token() or self._config.value("token", environment)

    def connection_defaults(self) -> dict:
        """See ``ZenodoService.connection_defaults``."""
        return {
            "environment": self._config.environment(),
            "communities": self._config.value("communities"),
            "communities_by_environment": {env: self._config.value("communities", env) for env in ENVIRONMENTS},
            "output_dir": str(self._config.output_dir()),
            "version": DEFAULT_VERSION,
            "timeout": DEFAULT_IMAGE_TIMEOUT,
            "has_token": bool(self._token_of(None)),
            # Per environment: the wizard's selector can differ from the saved default.
            "has_token_by_environment": {env: bool(self._token_of(env)) for env in ENVIRONMENTS},
        }

    def resolve_token(self, token: str | None, environment: str | None = None) -> str:
        """See ``ZenodoService.resolve_token``."""
        resolved = token or self._token_of(environment)
        if not resolved:
            raise MissingCredentials("Missing Zenodo token — provide one, or save it in the configuration first.")
        return resolved

    def save_config(self, environment: Environment | None, communities: str | None, token: str | None) -> None:
        """See ``ZenodoService.save_config``."""
        self._config.save(environment, communities, token)

    def test_token(self, token: str, environment: str) -> dict:
        """See ``ZenodoService.test_token``."""
        status = self._api.token_status(environment, token)
        if status in (401, 403):
            raise BadCredentials(f"Incorrect or expired Zenodo token (HTTP {status}).")
        if status != 200:
            raise RepositoryError(f"Zenodo returned an unexpected error (HTTP {status}).")
        return {"ok": True}

    def search_depositions(self, environment: str, token: str, query: str | None = None) -> list[dict]:
        """See ``ZenodoService.search_depositions``."""
        depositions = self._api.published(environment, token, query)
        # Only records published before "version" was sent lack it: read from their CITATION.cff.
        versions = self._export.citation_versions({
            str(d["id"]): f"{base_url(environment)}/api/records/{d['id']}/files/{CITATION_FILENAME}/content"
            for d in depositions if not (d.get("metadata") or {}).get("version")
        })
        return [deposition_summary(d, versions) for d in depositions]

    def download_files(self, *, environment: str, deposition_id: int, token: str, target_dir: Path) -> Path:
        """See ``ZenodoService.download_files``."""
        self._api.download_files(token, self._api.get(environment, token, deposition_id), target_dir)
        return target_dir

    # ── the publication ──

    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: RecordLimits, hfh_repo_id: Optional[str] = None,
        self_contained: Optional[bool] = None, version: str = DEFAULT_VERSION, image_timeout: int = DEFAULT_IMAGE_TIMEOUT,
        overwrite: bool = False, fit_archive_size: bool = True, max_zip_bytes: Optional[int] = None,
        min_image_edge: int = DEFAULT_MIN_IMAGE_EDGE, media_dir: Optional[Path] = None,
        media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """See ``ZenodoService.prepare``."""
        if not self._files.is_directory(input_dir):
            raise NotPrepared(
                f"{input_dir} does not exist — generate the package first with 'trapper download' "
                "(or pass --input-dir pointing to where you downloaded it)."
            )
        export = self._export
        meta = export.metadata(input_dir)
        product_type = meta["product_type"]
        require_release_tag(meta)
        if self_contained is None:
            # A software application is archived with its code: a record that only cites a repository is lost with it.
            self_contained = product_type == SOFTWARE or (product_type == CAMTRAPDP and not hfh_repo_id)
        if export.always_mirrors(product_type):
            self_contained = True
        if self_contained and hfh_repo_id:
            self._say(
                "[yellow]⚠ Both --self-contained and --hfh-repo-id were given — --self-contained "
                "takes precedence, --hfh-repo-id is ignored for the filePath rewrite (it's still "
                "used to link the HuggingFace Hub dataset from README.md).[/yellow]"
            )
        export.ensure_output_dir(output_dir, overwrite=overwrite, source=input_dir, media_dir=media_dir)
        self._say(f"Copying the product from {input_dir} to {output_dir} ...")
        export.copy_product(
            input_dir, output_dir, product_type=product_type, mirror=self_contained, image_timeout=image_timeout,
            media_dir=media_dir, media_cache_dir=media_cache_dir,
            # A YOLO dataset ends up zipped: its images are zipped straight from where they are.
            media_in_place=product_type == YOLO,
        )
        if not self_contained and hfh_repo_id:
            rewritten = export.link_media_to_hub(output_dir, product_type, hfh_repo_id)
            self._say(f"  {rewritten} media reference(s) now pointing to HuggingFace Hub.")

        version = meta.get("version") or version
        license_ = meta["license"]
        publisher = meta.get("publisher")
        holders = meta.get("copyright_holders") or []
        released = datetime.now().date().isoformat()
        self.write_readme(
            output_dir, version, product_type, title=meta["title"], description=meta["description"],
            license_id=license_["id"], authors=meta["authors"], date_released=released, hfh_repo_id=hfh_repo_id,
            homepage=meta.get("homepage"), self_contained=self_contained, publisher=publisher, copyright_holders=holders,
        )
        export.write_license(output_dir, product_type, license_)
        export.write_citation(
            output_dir, title=meta["title"], message=citation_message(product_type), authors=meta["authors"],
            contact=meta.get("contact") or [], version=version, date_released=released, license_id=license_["id"],
            repository_code=REPOSITORY_CODE, publisher=publisher, copyright_holders=holders, product_type=product_type,
            keywords=meta.get("keywords"),
        )
        if self_contained or product_type == SOFTWARE:
            # The documents that go beside the README (a dataset's quality report, its data dictionary…; the codemeta.json of a
            # software, which a reference-only record has too).
            for name in export.write_documentation(output_dir, product_type):
                self._say(f"  Wrote {name}")

        record_bytes = gb_to_bytes(metadata.max_record_size_gb)
        file_bytes = max_zip_bytes or gb_to_bytes(metadata.max_file_size_gb)
        if self_contained:
            name = zip_filename(product_type)
            # An explicit size wins; else the settings' limit; else Zenodo's own cap.
            limit = file_bytes or record_bytes or DEFAULT_MAX_ZIP_BYTES
            if product_type == CAMTRAPDP and fit_archive_size:
                export.fit_images(output_dir, target_bytes=limit, min_edge=min_image_edge)
            if product_type == YOLO:
                # Built only if it can fit: its size is known from the files it will hold.
                export.check_repository_limits(
                    output_dir, repository="Zenodo", max_record_bytes=record_bytes, max_files=metadata.max_files,
                    max_file_bytes=file_bytes, planned=[(name, export.planned_zip_size(output_dir))],
                )
            export.bundle_local_zip(input_dir, output_dir, product_type, name, embed_images=True)
            export.drop_zipped_sources(output_dir, product_type, meta, name)
            if product_type == CAMTRAPDP:
                size = self._files.size(output_dir / name)
                if size > limit:
                    raise LimitExceeded(
                        f"{name} is {size / 1024**3:.2f} GiB, over Zenodo's own "
                        f"{limit / 1024**3:.2f} GiB per-file upload limit"
                        + (" even after resizing images" if fit_archive_size else "")
                        + " — try a smaller --min-image-edge, or use --hfh-repo-id (Link mode) instead, "
                        "which doesn't bundle any image into the record itself."
                    )
        elif hfh_repo_id and product_type == CAMTRAPDP:
            # media.csv points to the Hub: with the same remote zip, this record serves as GBIF's archive on its own.
            export.write_remote_zip(output_dir)
        export.write_checksums(output_dir)
        export.check_repository_limits(
            output_dir, repository="Zenodo", max_record_bytes=record_bytes, max_files=metadata.max_files,
            max_file_bytes=file_bytes,
        )
        self._say(f"[green]✔  Zenodo record prepared in {output_dir}[/green]")
        return output_dir

    def write_readme(
        self, export_dir: Path, version: str, product_type: str, *, title: str, description: str, license_id: str,
        authors: list, date_released: str, hfh_repo_id: Optional[str], homepage: Optional[str] = None,
        self_contained: bool, publisher: Optional[dict] = None, copyright_holders: Optional[list[str]] = None,
    ) -> Path:
        """See ``ZenodoService.write_readme``."""
        return self._export.write_readme(export_dir, product_type, {
            "dataset_name": title, "version": version, "description": description,
            "hfh_repo_id": hfh_repo_id or PLACEHOLDER_REPO_ID, "homepage": homepage, "self_contained": self_contained,
            "zip_filename": zip_filename(product_type), "license_id": license_id, "repository_code": REPOSITORY_CODE,
            "record_noun": "record", "format_template": f"zenodo/_readme-format-{product_type}.md.j2",
            "location_template": None,
            "apa_citation": format_apa_citation(
                authors=authors, title=title, version=version, date_released=date_released,
                publisher=(publisher or {}).get("name") or "Zenodo",
                url=citation_url(self_contained=self_contained, hfh_repo_id=hfh_repo_id, homepage=homepage),
                copyright_holders=copyright_holders, product_type=product_type,
            ),
        })

    def _record(self, output_dir: Path) -> dict:
        """The local record of an upload.

        Args:
            output_dir: The folder of the record.

        Returns:
            It.

        Raises:
            NotPrepared: There is no zenodo_record.json.
        """
        record = self._files.read_record(output_dir, RECORD_FILENAME)
        if record is None:
            raise NotPrepared(
                f"{output_dir / RECORD_FILENAME} not found — run 'zenodo upload' before 'zenodo release'/'zenodo sync-doi'."
            )
        return record

    def record_environment(self, output_dir: Path) -> str:
        """See ``ZenodoService.record_environment``."""
        return self._record(output_dir)["environment"]

    def upload(
        self, output_dir: Path, *, token: str, environment: str, communities: Optional[str], hfh_repo_id: Optional[str],
        existing_deposition_id: Optional[str] = None,
    ) -> dict:
        """See ``ZenodoService.upload``."""
        meta = self._export.metadata(output_dir)
        zenodo_metadata = build_zenodo_metadata(
            title=meta["title"], description=meta["description"], authors=meta["authors"],
            license_id=meta["license"]["id"], communities=communities,
            related_identifier_url=hub_url(hfh_repo_id, hub_kind(meta.get("product_type"))) if hfh_repo_id else None,
            version=meta.get("version"), collection_period=meta.get("collection_period"),
            product_type=meta.get("product_type"), training_dataset=meta.get("training_dataset"), code_url=meta.get("code_url"),
            keywords=meta.get("keywords"), language=meta.get("language"), grants=meta.get("grants"),
            references=meta.get("references"), contact=meta.get("contact"), contributors=meta.get("contributors"),
            related_works=meta.get("related_works"), repository_code=meta.get("repository_code"), release_tag=meta.get("release_tag"),
            documentation_url=meta.get("documentation_url"),
        )
        api = self._api
        checksums: dict[str, str] = {}  # of what the deposition holds
        record = self._files.read_record(output_dir, RECORD_FILENAME)
        held: dict[str, str] = {}  # what a reused deposition lists, by name: its id
        if record is not None:
            if record.get("environment", environment) != environment:
                raise InvalidRequest(
                    f"zenodo_record.json in this folder is of Zenodo {record['environment']}, not of {environment}. Use another "
                    "output folder, or delete that file to start a new record."
                )
            deposition_id = record["deposition_id"]
            self._say(f"Reusing the existing Zenodo deposition: {deposition_id}")
            deposition = api.get(environment, token, deposition_id)
            if is_already_published(deposition):
                raise AlreadyPublished(
                    f"Deposition {deposition_id} is already published — it cannot be modified. "
                    "For a new version, delete zenodo_record.json and run 'zenodo upload' again "
                    "(this will create a new deposition, unrelated to the already-published one)."
                )
            # Until this upload ends the draft is not to be released: it may be left half changed.
            self._files.write_record(output_dir, RECORD_FILENAME, {**record, "uploaded": False})
            # What the deposition holds is the truth of what was sent, not any local state.
            checksums = {f["filename"]: f["checksum"].removeprefix("md5:") for f in deposition.get("files", []) if f.get("checksum")}
            held = {f["filename"]: f["id"] for f in deposition.get("files", [])}
        elif existing_deposition_id:
            self._say(f"Creating a new version of Zenodo deposition {existing_deposition_id}...")
            deposition = api.new_version(environment, token, existing_deposition_id)
            deposition_id = deposition["id"]
            self._record_draft(output_dir, deposition_id, environment)
            for f in deposition.get("files", []):
                api.delete_file(environment, token, deposition_id, f["id"])
        else:
            self._say("Creating a new deposition on Zenodo...")
            deposition_id = api.create(environment, token)["id"]
            self._record_draft(output_dir, deposition_id, environment)

        # What the page shows if the README does not render: the classes, the files, how to cite.
        summary = self._export.record_summary(output_dir, meta.get("product_type") or "")
        if summary:
            # HTML, so that the text before it is a paragraph and the headings that follow are not run into it.
            zenodo_metadata["description"] = "".join(
                f"<p>{escape(paragraph.strip())}</p>" for paragraph in (zenodo_metadata.get("description") or "").split("\n\n") if paragraph.strip()
            ) + f"\n{summary}"
        deposition = api.update_metadata(environment, token, deposition_id, zenodo_metadata)
        bucket_url = deposition.get("links", {}).get("bucket")
        if not bucket_url:
            raise RepositoryError("Zenodo's response does not include links.bucket — files cannot be uploaded.")

        doi = extract_reserved_doi(deposition)
        doi = doi_of_environment(doi, environment) if doi else doi
        record_url = deposition.get("links", {}).get("html") or f"{base_url(environment)}/deposit/{deposition_id}"
        if doi:
            self.cite_doi(output_dir / CITATION_FILENAME, doi=doi, record_url=record_url, environment=environment)
            self._files.replace_text(output_dir / README_FILENAME, PLACEHOLDER_CITATION_URL, readme_doi_text(doi, environment))
            self._export.write_checksums(output_dir)
            self._say(f"[green]✔  DOI reserved ahead of upload: {doi}[/green]")

        files = [p for p in self._files.files(output_dir) if p.name not in (RECORD_FILENAME, *BOOKKEEPING_FILENAMES)]
        # Skipped only when the deposition holds the same content: a file patched since (a DOI of another repository) goes
        # again, and replaces the one of its name.
        unchanged = {p.name for p in files if p.name in checksums and checksums[p.name] == self._files.md5(p)}
        to_upload = [p for p in files if p.name not in unchanged]
        for path in files:
            if path.name in unchanged:
                self._say(f"  [green]✓[/green] {path.name} (already uploaded, skipped)")
        # A draft used before may hold files the folder no longer has: left there, they would be published.
        for name in sorted(set(held) - {p.name for p in files}):
            api.delete_file(environment, token, deposition_id, held[name])
            self._say(f"  [yellow]✗[/yellow] {name} (no longer in the output folder, removed from the draft)")
        self._say(f"Uploading {len(to_upload)} file(s) to deposition {deposition_id} ...")
        for path in to_upload:
            api.upload_file(bucket_url, token, path)
            self._say(f"  [green]✓[/green] {path.name}")

        names = {p.name for p in files}
        preview = next((n for n in (PREVIEW_PICTURE_FILENAME, DEFAULT_PREVIEW_FILENAME) if n in names), None)
        copyright_text = format_copyright(meta.get("copyright_holders") or [], datetime.now().year)
        if preview or copyright_text:
            # Only how the record's page looks: never worth failing the upload.
            try:
                api.set_default_preview(environment, token, deposition_id, preview, copyright_text=copyright_text)
                if preview:
                    self._say(f"  {preview} set as the record's default preview.")
                if copyright_text:
                    self._say(f"  Copyright set: {copyright_text}")
            except Exception as exc:
                self._say(f"[yellow]⚠ Could not set the default preview / copyright ({exc}).[/yellow]")

        record = {
            "deposition_id": deposition_id, "environment": environment, "doi": doi, "record_url": record_url,
            "published": False,
        }
        self._files.write_record(output_dir, RECORD_FILENAME, record)
        self._say(f"[green]✔  Deposition {deposition_id} prepared (reserved DOI: {doi or 'not yet available'}).[/green]")
        return record

    def _record_draft(self, output_dir: Path, deposition_id: int, environment: str) -> None:
        """Records a deposition as soon as it exists, so that an upload that is cut goes on with it instead of making another.

        Args:
            output_dir: The folder of the record.
            deposition_id: The deposition.
            environment: ``sandbox`` or ``production``.
        """
        self._files.write_record(output_dir, RECORD_FILENAME, {
            "deposition_id": deposition_id, "environment": environment, "doi": None,
            "record_url": f"{base_url(environment)}/deposit/{deposition_id}", "published": False, "uploaded": False,
        })

    def release(self, output_dir: Path, *, token: str) -> dict:
        """See ``ZenodoService.release``."""
        record = self._record(output_dir)
        if record.get("uploaded") is False:
            raise NotPrepared("The upload to this Zenodo draft did not finish: run 'zenodo upload' again before releasing it.")
        environment, deposition_id = record["environment"], record["deposition_id"]
        deposition = self._api.get(environment, token, deposition_id)
        if is_already_published(deposition):
            self._say(f"Deposition {deposition_id} was already published.")
        else:
            self._say(f"Publishing deposition {deposition_id} ...")
            self._api.publish(environment, token, deposition_id)
            deposition = self._api.get(environment, token, deposition_id)

        doi = extract_reserved_doi(deposition)
        if not doi:
            raise RepositoryError(f"Zenodo did not return a DOI for deposition {deposition_id}.")
        doi = doi_of_environment(doi, environment)
        links = deposition.get("links", {})
        record.update({
            "doi": doi, "record_url": links.get("record_html") or links.get("html") or record["record_url"],
            "published": True,
        })
        self._files.write_record(output_dir, RECORD_FILENAME, record)
        self.cite_doi(output_dir / CITATION_FILENAME, doi=doi, record_url=record["record_url"], environment=environment)
        self._export.write_checksums(output_dir)
        self._say(f"[green]✔  Published — DOI: {doi} ({record['record_url']})[/green]")
        return record

    # ── the DOI ──

    def cite_doi(self, citation_path: Path, *, doi: str, record_url: str, environment: str) -> None:
        """See ``ZenodoService.cite_doi``."""
        if environment == "sandbox":
            changed = self._export.add_identifier(
                citation_path, value=doi, kind="doi", url=None, description=SANDBOX_DOI_DESCRIPTION, allow_as_primary=False,
            )
            if changed and self._files.is_file(citation_path):
                self._files.set_notes(citation_path, SANDBOX_NOTES)
        else:
            self._export.add_identifier(citation_path, value=doi, kind="doi", url=record_url, description="Zenodo DOI")

    def sync_doi(self, *, zenodo_output_dir: Path, hfh_output_dir: Path) -> str:
        """See ``ZenodoService.sync_doi``."""
        record = self._record(zenodo_output_dir)
        doi = record.get("doi")
        if not doi or not record.get("published"):
            raise NotPrepared(
                f"The Zenodo deposition in {zenodo_output_dir} is not published yet — run 'zenodo release' first."
            )
        citation = hfh_output_dir / CITATION_FILENAME
        if not self._files.is_file(citation):
            raise NotPrepared(f"{citation} not found — run 'hfh prepare' first.")
        self.cite_doi(citation, doi=doi, record_url=record["record_url"], environment=record["environment"])
        # The sandbox DOI is written too, with the note that it is only for testing; a real record is cited by its address.
        cited = readme_doi_text(doi, "sandbox") if record["environment"] == "sandbox" else record["record_url"]
        self._export.set_readme_citation_url(hfh_output_dir / README_FILENAME, cited)
        self._export.write_checksums(hfh_output_dir)
        self._say(f"[green]✔  DOI {doi} reflected in {citation}.[/green]")
        self._say("   Re-upload with [bold]hfh upload[/bold] to publish the change.")
        return doi

    def publish_doi_to_hfh(self, *, environment: str, deposition_id: int, token: str, hfh_repo_id: str, hfh_token: str) -> dict:
        """See ``ZenodoService.publish_doi_to_hfh``."""
        deposition = self._api.get(environment, token, deposition_id)
        links = deposition.get("links", {})
        record = {
            "environment": environment, "deposition_id": deposition_id, "doi": _published_doi(deposition, environment),
            "record_url": links.get("record_html") or links.get("html") or f"{base_url(environment)}/deposit/{deposition_id}",
            "published": is_already_published(deposition),
        }

        def edit(hfh_dir: Path) -> str:
            """Writes the DOI in the citation of the downloaded dataset.

            Args:
                hfh_dir: Where its files are.

            Returns:
                The DOI.
            """
            with self._files.scratch_folder("zenodo-record-") as record_dir:
                self._files.write_record(record_dir, RECORD_FILENAME, record)
                return self.sync_doi(zenodo_output_dir=record_dir, hfh_output_dir=hfh_dir)

        doi = self._hfh.sync_in_repo(
            repo_id=hfh_repo_id, token=hfh_token, edit=edit,
            commit_message=f"Sync Zenodo DOI ({record['doi']}) via wildintel-publisher",
        )
        return {"doi": doi, "repo_url": self._hfh.page_of(hfh_repo_id, hfh_token)}

    # ── after publishing, and in the background ──

    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """See ``ZenodoService.copy_prepared_output``."""
        self._export.copy_core(output_dir, target_dir, self._export.metadata(output_dir)["product_type"])
        self._files.copy_present([RECORD_FILENAME], output_dir, target_dir)
        return target_dir

    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, mirror_images: bool,
        hfh_repo_id: str | None, environment: str, communities: str | None, token: str, output_mode: str = "prepared",
    ) -> str:
        """See ``ZenodoService.start_publish``."""
        output_dir = output_dir or self._config.output_dir()
        task_id = str(uuid.uuid4())
        self._tasks[task_id] = {
            "status": "running", "stage": "preparing", "doi": None, "record_url": None, "output_dir": None, "error": None,
        }
        limits = self._config.limits()

        async def _run() -> None:
            """Runs the publication, leaving how it ends in its status; it raises nothing."""
            try:
                with self._files.scratch_folder("zenodo-build-") as build_dir:
                    await asyncio.to_thread(
                        self.prepare, input_dir=input_dir, output_dir=build_dir, metadata=limits,
                        hfh_repo_id=hfh_repo_id, self_contained=mirror_images, version=version, image_timeout=timeout,
                        overwrite=True,
                    )
                    self._tasks[task_id]["stage"] = "uploading"
                    await asyncio.to_thread(
                        self.upload, build_dir, token=token, environment=environment, communities=communities,
                        hfh_repo_id=hfh_repo_id,
                    )
                    self._tasks[task_id]["stage"] = "releasing"
                    record = await asyncio.to_thread(self.release, build_dir, token=token)
                    await asyncio.to_thread(self.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)
                    self._tasks[task_id] = {
                        "status": "done", "stage": "done", "doi": record.get("doi"), "record_url": record.get("record_url"),
                        "output_dir": str(input_dir if output_mode == "passthrough" else output_dir), "error": None,
                    }
            except Exception as exc:
                self._tasks[task_id] = {
                    "status": "error", "stage": self._tasks[task_id]["stage"],
                    "doi": None, "record_url": None, "output_dir": None, "error": str(exc),
                }

        background.start(_run(), self._running)
        return task_id

    def publish_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``ZenodoService.publish_status``."""
        return self._tasks.get(task_id)


def _published_doi(deposition: dict, environment: str) -> Optional[str]:
    """The DOI of a deposition, with the prefix of its environment.

    Args:
        deposition: Zenodo's deposition.
        environment: ``sandbox`` or ``production``.

    Returns:
        The DOI, or None.
    """
    doi = extract_reserved_doi(deposition)
    return doi_of_environment(doi, environment) if doi else None
