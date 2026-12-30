"""Publishing a product on B2SHARE (EUDAT): prepare, upload, release; the community reviews what is submitted."""
from __future__ import annotations

import asyncio
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareApi, B2ShareConfig, B2ShareService, RecordLimits
from wildintel_publisher.modules.repositories.b2share.domain.record import (
    CITATION_FILENAME,
    DEFAULT_MAX_ZIP_BYTES,
    DEFAULT_MIN_IMAGE_EDGE,
    DEFAULT_VERSION,
    ENVIRONMENTS,
    PID_DESCRIPTION,
    PLACEHOLDER_CITATION_URL,
    PLACEHOLDER_REPO_ID,
    README_FILENAME,
    RECORD_FILENAME,
    REPOSITORY_CODE,
    api_base_url,
    base_url,
    build_b2share_metadata,
    build_pid_url,
    build_record_url,
    citation_url,
    draft_checksums,
    draft_entries,
    extract_pid,
    record_summary,
    zip_filename,
)
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.products.domain.citation import citation_message, format_apa_citation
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
from wildintel_publisher.shared.errors import AlreadyPublished, BadCredentials, InvalidRequest, LimitExceeded, MissingCredentials, NotPrepared, RepositoryError
from wildintel_publisher.shared.environment import Environment
from wildintel_publisher.shared import background


class B2ShareUseCases(B2ShareService):
    """The use cases of the publication on B2SHARE, over its ports: ``B2ShareService``."""
    def __init__(
        self, config: B2ShareConfig, api: B2ShareApi, files: RecordFiles, export: ProductExport, hfh: HFHService,
        tasks: dict[str, dict[str, Any]], say: Callable[[str], None],
    ) -> None:
        """Builds the use cases.

        Args:
            config: The settings and the environment.
            api: B2SHARE.
            files: The files of a record.
            export: What builds the export of a product.
            hfh: Hugging Face Hub, to write the PID there.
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
        """See ``B2ShareService.connection_defaults``."""
        return {
            "environment": self._config.environment(),
            "community_id": self._config.value("community_id"),
            "community_id_by_environment": {env: self._config.value("community_id", env) for env in ENVIRONMENTS},
            "output_dir": str(self._config.output_dir()),
            "version": DEFAULT_VERSION,
            "timeout": DEFAULT_IMAGE_TIMEOUT,
            "has_token": bool(self._token_of(None)),
            # Per environment: the wizard's selector can differ from the saved default.
            "has_token_by_environment": {env: bool(self._token_of(env)) for env in ENVIRONMENTS},
        }

    def resolve_token(self, token: str | None, environment: str | None = None) -> str:
        """See ``B2ShareService.resolve_token``."""
        resolved = token or self._token_of(environment)
        if not resolved:
            raise MissingCredentials("Missing B2SHARE token — provide one, or save it in the configuration first.")
        return resolved

    def save_config(self, environment: Environment | None, community_id: str | None, token: str | None) -> None:
        """See ``B2ShareService.save_config``."""
        self._config.save(environment, community_id, token)

    def test_token(self, token: str, environment: str) -> dict:
        """See ``B2ShareService.test_token``."""
        status = self._api.token_status(environment, token)
        if status in (401, 403):
            raise BadCredentials(f"Incorrect or expired B2SHARE token (HTTP {status}).")
        if status != 200:
            raise RepositoryError(f"B2SHARE returned an unexpected error (HTTP {status}).")
        return {"ok": True}

    def search_records(self, environment: str, token: str, query: str | None = None) -> list[dict]:
        """See ``B2ShareService.search_records``."""
        found = self._api.published(environment, token, query)
        # One entry per dataset: every version of a record is listed, only the latest is kept.
        latest = [r for r in found if (r.get("versions") or {}).get("is_latest", True)]
        versions = self._export.citation_versions({
            str(r["id"]): f"{api_base_url(environment)}/records/{r['id']}/files/{CITATION_FILENAME}/content"
            for r in latest if not (r.get("metadata") or {}).get("version")
        })
        return [record_summary(r, versions) for r in latest]

    def download_draft_files(self, *, environment: str, record_id: str, token: str, target_dir: Path) -> Path:
        """See ``B2ShareService.download_draft_files``."""
        record = self._api.get(environment, token, record_id, draft=True)
        self._api.download_draft_files(environment, token, record_id, draft_entries(record), target_dir)
        return target_dir

    # ── the publication ──

    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: RecordLimits, hfh_repo_id: Optional[str] = None,
        self_contained: Optional[bool] = None, version: str = DEFAULT_VERSION, image_timeout: int = DEFAULT_IMAGE_TIMEOUT,
        overwrite: bool = False, fit_archive_size: bool = True, max_zip_bytes: Optional[int] = None,
        min_image_edge: int = DEFAULT_MIN_IMAGE_EDGE, media_dir: Optional[Path] = None,
        media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """See ``B2ShareService.prepare``."""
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
            # An explicit size wins; else the settings' limit; else B2SHARE's own cap.
            limit = file_bytes or record_bytes or DEFAULT_MAX_ZIP_BYTES
            if product_type == CAMTRAPDP and fit_archive_size:
                export.fit_images(output_dir, target_bytes=limit, min_edge=min_image_edge)
            if product_type == YOLO:
                # Built only if it can fit: its size is known from the files it will hold.
                export.check_repository_limits(
                    output_dir, repository="B2SHARE", max_record_bytes=record_bytes, max_files=metadata.max_files,
                    max_file_bytes=file_bytes, planned=[(name, export.planned_zip_size(output_dir))],
                )
            export.bundle_local_zip(input_dir, output_dir, product_type, name, embed_images=True)
            export.drop_zipped_sources(output_dir, product_type, meta, name)
            if product_type == CAMTRAPDP:
                size = self._files.size(output_dir / name)
                if size > limit:
                    raise LimitExceeded(
                        f"{name} is {size / 1024**3:.2f} GiB, over B2SHARE's own "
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
            output_dir, repository="B2SHARE", max_record_bytes=record_bytes, max_files=metadata.max_files,
            max_file_bytes=file_bytes,
        )
        mode = "self-contained (with images, exactly like zenodo)" if self_contained else (
            "linked to HuggingFace Hub" if hfh_repo_id else "no image handling"
        )
        self._say(f"[green]✔  B2SHARE record prepared in {output_dir} ({mode}).[/green]")
        return output_dir

    def write_readme(
        self, export_dir: Path, version: str, product_type: str, *, self_contained: bool, title: str, description: str,
        license_id: str, authors: list, date_released: str, hfh_repo_id: Optional[str], homepage: Optional[str] = None,
        publisher: Optional[dict] = None, copyright_holders: Optional[list[str]] = None,
    ) -> Path:
        """See ``B2ShareService.write_readme``."""
        return self._export.write_readme(export_dir, product_type, {
            "dataset_name": title, "version": version, "description": description,
            "hfh_repo_id": hfh_repo_id or PLACEHOLDER_REPO_ID, "homepage": homepage, "self_contained": self_contained,
            "zip_filename": zip_filename(product_type), "license_id": license_id, "repository_code": REPOSITORY_CODE,
            "record_noun": "record", "format_template": f"b2share/_readme-format-{product_type}.md.j2",
            "location_template": None,
            "apa_citation": format_apa_citation(
                authors=authors, title=title, version=version, date_released=date_released,
                publisher=(publisher or {}).get("name") or "B2SHARE (EUDAT)",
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
            NotPrepared: There is no b2share_record.json.
        """
        record = self._files.read_record(output_dir, RECORD_FILENAME)
        if record is None:
            raise NotPrepared(
                f"{output_dir / RECORD_FILENAME} not found — run 'b2share upload' before 'b2share release'/'b2share sync-pid'."
            )
        return record

    def record_environment(self, output_dir: Path) -> str:
        """See ``B2ShareService.record_environment``."""
        return self._record(output_dir)["environment"]

    def upload(
        self, output_dir: Path, *, token: str, environment: str, community_id: str, hfh_repo_id: Optional[str],
        existing_record_id: Optional[str] = None,
    ) -> dict:
        """See ``B2ShareService.upload``."""
        meta = self._export.metadata(output_dir)
        body = build_b2share_metadata(
            title=meta["title"], description=meta["description"], authors=meta["authors"],
            license_id=meta["license"]["id"],
            related_identifier_url=hub_url(hfh_repo_id, hub_kind(meta.get("product_type"))) if hfh_repo_id else None,
            version=meta.get("version"), keywords=meta.get("keywords"), product_type=meta.get("product_type"),
            training_dataset=meta.get("training_dataset"), code_url=meta.get("code_url"), related_works=meta.get("related_works"),
            references=meta.get("references"), language=meta.get("language"),
        )
        api = self._api
        held: set[str] = set()  # what the draft lists, whole or not
        checksums: dict[str, str] = {}
        record = self._files.read_record(output_dir, RECORD_FILENAME)
        if record is not None:
            if record.get("environment", environment) != environment:
                raise InvalidRequest(
                    f"b2share_record.json in this folder is of B2SHARE {record['environment']}, not of {environment}. Use another "
                    "output folder, or delete that file to start a new record."
                )
            record_id = record["record_id"]
            self._say(f"Reusing the existing B2SHARE draft: {record_id}")
            remote = api.get(environment, token, record_id, draft=True)
            if record.get("published"):
                raise AlreadyPublished(
                    f"Record {record_id} is already published — it cannot be modified. "
                    "For a new version, delete b2share_record.json and run 'b2share upload' again "
                    "(this will create a new draft, unrelated to the already-published one)."
                )
            # Until this upload ends the draft is not to be released: it may be left half changed.
            record = {**record, "uploaded": False}
            self._files.write_record(output_dir, RECORD_FILENAME, record)
            if record.get("review_requested") is False:  # cut before it could ask to join the community
                self._say(f"Requesting inclusion in community {community_id} ...")
                try:
                    api.request_review(environment, token, record_id, community_id)
                    del record["review_requested"]
                    self._files.write_record(output_dir, RECORD_FILENAME, record)
                except RuntimeError as exc:
                    # It may have been asked and only the answer lost: that must not stop every retry. Asked again next time.
                    self._say(f"[yellow]⚠ Could not request inclusion in the community ({exc}).[/yellow]")
            # The metadata of now, not that of the first upload. The DOI already reserved is sent back: left out, it may be lost.
            kept = {"pids": remote["pids"]} if remote.get("pids") else {}
            api.update_draft(environment, token, record_id, {**body, **kept})
            remote = api.get(environment, token, record_id, draft=True)
            # What the draft holds is the truth of what was sent, not any local state.
            held, checksums = draft_entries(remote), draft_checksums(remote)
        elif existing_record_id:
            self._say(f"Creating a new version of B2SHARE record {existing_record_id}...")
            record_id = api.new_version(environment, token, existing_record_id)["id"]
            self._record_draft(output_dir, record_id, environment, {"id": record_id})
            # The draft starts with the previous version's metadata: replaced by what the product says now.
            api.update_draft(environment, token, record_id, body)
            # Whatever it got from the version before is compared with the folder, as in a draft used again.
            remote = api.get(environment, token, record_id, draft=True)
            held, checksums = draft_entries(remote), draft_checksums(remote)
        else:
            self._say("Creating a new draft on B2SHARE...")
            remote = api.create_draft(environment, token, body)
            record_id = remote["id"]
            self._record_draft(output_dir, record_id, environment, remote, review_requested=False)
            self._say(f"Requesting inclusion in community {community_id} ...")
            api.request_review(environment, token, record_id, community_id)
            self._record_draft(output_dir, record_id, environment, remote)

        pid, kind = extract_pid(remote)
        if not pid:
            try:
                reserved = api.reserve_doi(environment, token, record_id)
            except RuntimeError as exc:
                reserved = None
                self._say(
                    f"[yellow]⚠ Could not reserve a DOI ahead of upload — it'll only be known after "
                    f"'b2share release' instead. ({exc})[/yellow]"
                )
            if reserved:
                pid, kind = reserved, "doi"

        if kind == "doi" and pid and (doi_url := build_pid_url(pid, "doi")):
            self.cite_pid(output_dir / CITATION_FILENAME, pid=pid, pid_kind="doi", record_url=doi_url)
            self._files.replace_text(output_dir / README_FILENAME, PLACEHOLDER_CITATION_URL, doi_url)
            self._export.write_checksums(output_dir)
            self._say(f"[green]✔  DOI reserved ahead of upload: {pid}[/green]")

        files = [p for p in self._files.files(output_dir) if p.name not in (RECORD_FILENAME, *BOOKKEEPING_FILENAMES)]
        # Skipped only when the draft holds the same content: a file patched since (a DOI of another repository) goes again.
        unchanged = {p.name for p in files if p.name in checksums and checksums[p.name] == self._files.md5(p)}
        to_upload = [p for p in files if p.name not in unchanged]
        for path in files:
            if path.name in unchanged:
                self._say(f"  [green]✓[/green] {path.name} (already uploaded, skipped)")
        # A draft used before may hold files the folder no longer has: left there, they would be published.
        for name in sorted(held - {p.name for p in files}):
            api.delete_file(environment, token, record_id, name)
            self._say(f"  [yellow]✗[/yellow] {name} (no longer in the output folder, removed from the draft)")
        self._say(f"Uploading {len(to_upload)} metadata file(s) to draft {record_id} ...")
        for path in to_upload:
            if path.name in held:
                api.delete_file(environment, token, record_id, path.name)
            api.upload_file(environment, token, record_id, path)
            self._say(f"  [green]✓[/green] {path.name}")

        pending = {"review_requested": False} if record and record.get("review_requested") is False else {}
        record = {
            "record_id": record_id, "environment": environment, "pid": pid, "pid_kind": kind,
            "record_url": build_record_url(base_url(environment), remote), "published": False, **pending,
        }
        self._files.write_record(output_dir, RECORD_FILENAME, record)
        if pid:
            self._say(f"[green]✔  Draft {record_id} prepared, with DOI {pid} already reserved ahead of publication.[/green]")
        else:
            self._say(
                f"[green]✔  Draft {record_id} prepared (DOI not reserved yet — 'b2share release' will assign "
                "one, possibly pending approval by a moderator of the EUDAT community).[/green]"
            )
        return record

    def _record_draft(
        self, output_dir: Path, record_id: str, environment: str, remote: dict, *, review_requested: bool = True,
    ) -> None:
        """Records a draft as soon as it exists, so that an upload that is cut goes on with it instead of making another.

        Args:
            output_dir: The folder of the record.
            record_id: The draft.
            environment: ``sandbox`` or ``production``.
            remote: What B2SHARE says of it.
            review_requested: False while a new draft has not asked to join its community.
        """
        self._files.write_record(output_dir, RECORD_FILENAME, {
            "record_id": record_id, "environment": environment, "pid": None, "pid_kind": None,
            "record_url": build_record_url(base_url(environment), remote), "published": False, "uploaded": False,
            **({} if review_requested else {"review_requested": False}),
        })

    def _published_or_draft(self, environment: str, token: str, record_id: str) -> tuple[dict, bool]:
        # The published view does not exist until a moderator accepts the record.
        """A record as published, or its draft: the published view does not exist until a moderator accepts it.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.

        Returns:
            The record, and whether it is the published one.

        Raises:
            RepositoryError: Neither can be read.
        """
        try:
            return self._api.get(environment, token, record_id), True
        except RuntimeError:
            return self._api.get(environment, token, record_id, draft=True), False

    def release(self, output_dir: Path, *, token: str) -> dict:
        """See ``B2ShareService.release``."""
        record = self._record(output_dir)
        if record.get("uploaded") is False:
            raise NotPrepared("The upload to this B2SHARE draft did not finish: run 'b2share upload' again before releasing it.")
        environment, record_id = record["environment"], record["record_id"]
        if record.get("published"):
            self._say(f"Record {record_id} had already been submitted for publication.")
        else:
            self._say(
                f"Submitting B2SHARE record {record_id} for community review (may require approval by a "
                "moderator of the EUDAT community)..."
            )
            self._api.submit_for_review(environment, token, record_id)

        remote, accepted = self._published_or_draft(environment, token, record_id)
        pid, kind = extract_pid(remote)
        record.update({
            "pid": pid, "pid_kind": kind,
            "record_url": build_record_url(base_url(environment), remote) or record.get("record_url"), "published": True,
            "accepted": accepted,
        })
        self._files.write_record(output_dir, RECORD_FILENAME, record)
        if pid:
            self.cite_pid(output_dir / CITATION_FILENAME, pid=pid, pid_kind=kind, record_url=record["record_url"])
            self._export.write_checksums(output_dir)
            if accepted:
                self._say(f"[green]✔  Published — PID/DOI: {pid} ({record['record_url']})[/green]")
            else:
                self._say(
                    f"[yellow]⚠ Submitted, and waiting for a moderator of the community: PID/DOI {pid} will not resolve until "
                    f"the record is accepted ({record['record_url']}). Run 'b2share release' again later, and then "
                    "'b2share sync-pid'.[/yellow]"
                )
        else:
            self._say(
                "[yellow]⚠ Record submitted for publication, but B2SHARE has not returned any "
                f"PID/DOI yet — it may be pending approval by a moderator of the EUDAT community. "
                f"Check {record['record_url']} later and run 'b2share sync-pid'.[/yellow]"
            )
        return record

    # ── the PID ──

    def cite_pid(self, citation_path: Path, *, pid: str, pid_kind: Optional[str], record_url: Optional[str]) -> None:
        """See ``B2ShareService.cite_pid``."""
        self._export.add_identifier(
            citation_path, value=pid, kind=pid_kind or "other", url=build_pid_url(pid, pid_kind) or record_url,
            description=PID_DESCRIPTION,
        )

    def sync_pid(self, *, b2share_output_dir: Path, hfh_output_dir: Path) -> Optional[str]:
        """See ``B2ShareService.sync_pid``."""
        record = self._record(b2share_output_dir)
        pid, kind = record.get("pid"), record.get("pid_kind")
        if record.get("accepted") is False:
            self._say(
                "[yellow]⚠ The B2SHARE record is still waiting for a moderator of the community, so its PID/DOI does not "
                "resolve yet: nothing was written. Once it is accepted, run 'b2share release' again and then "
                "'b2share sync-pid'.[/yellow]"
            )
            return None
        if not pid:
            self._say(
                "[yellow]⚠ There's no PID/DOI in the B2SHARE record yet — it's only assigned upon "
                "publishing (and may be pending approval by a moderator of the EUDAT community). "
                "Run 'b2share release' first, and try again later if it was pending.[/yellow]"
            )
            return None
        citation = hfh_output_dir / CITATION_FILENAME
        if not self._files.is_file(citation):
            raise NotPrepared(f"{citation} not found — run 'hfh prepare' first.")
        self.cite_pid(citation, pid=pid, pid_kind=kind, record_url=record.get("record_url"))
        pid_url = build_pid_url(pid, kind) or record.get("record_url")
        if pid_url:
            self._export.set_readme_citation_url(hfh_output_dir / README_FILENAME, pid_url)
        self._export.write_checksums(hfh_output_dir)
        self._say(f"[green]✔  PID/DOI {pid} reflected in {citation}.[/green]")
        self._say("   Re-upload with [bold]hfh upload[/bold] to publish the change.")
        return pid

    def publish_pid_to_hfh(self, *, environment: str, record_id: str, token: str, hfh_repo_id: str, hfh_token: str) -> dict:
        """See ``B2ShareService.publish_pid_to_hfh``."""
        remote, accepted = self._published_or_draft(environment, token, record_id)
        pid, kind = extract_pid(remote)
        record = {"accepted": accepted,
            "environment": environment, "record_id": record_id, "pid": pid, "pid_kind": kind,
            "record_url": build_record_url(base_url(environment), remote), "published": bool(pid),
        }

        def edit(hfh_dir: Path) -> Optional[str]:
            """Writes the PID in the citation of the downloaded dataset.

            Args:
                hfh_dir: Where its files are.

            Returns:
                The PID, or None.
            """
            with self._files.scratch_folder("b2share-record-") as record_dir:
                self._files.write_record(record_dir, RECORD_FILENAME, record)
                return self.sync_pid(b2share_output_dir=record_dir, hfh_output_dir=hfh_dir)

        synced = self._hfh.sync_in_repo(
            repo_id=hfh_repo_id, token=hfh_token, edit=edit,
            commit_message=f"Sync B2SHARE PID/DOI ({pid}) via wildintel-publisher",
        )
        return {"pid": synced, "repo_url": self._hfh.page_of(hfh_repo_id, hfh_token)}

    # ── after publishing, and in the background ──

    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """See ``B2ShareService.copy_prepared_output``."""
        self._export.copy_core(output_dir, target_dir, self._export.metadata(output_dir)["product_type"])
        self._files.copy_present([RECORD_FILENAME], output_dir, target_dir)
        return target_dir

    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, mirror_images: bool,
        hfh_repo_id: str | None, environment: str, community_id: str, token: str, output_mode: str = "prepared",
    ) -> str:
        """See ``B2ShareService.start_publish``."""
        output_dir = output_dir or self._config.output_dir()
        task_id = str(uuid.uuid4())
        self._tasks[task_id] = {
            "status": "running", "stage": "preparing", "pid": None, "record_url": None, "output_dir": None, "error": None,
        }
        limits = self._config.limits()

        async def _run() -> None:
            """Runs the publication, leaving how it ends in its status; it raises nothing."""
            try:
                with self._files.scratch_folder("b2share-build-") as build_dir:
                    await asyncio.to_thread(
                        self.prepare, input_dir=input_dir, output_dir=build_dir, metadata=limits,
                        hfh_repo_id=hfh_repo_id, self_contained=mirror_images, version=version, image_timeout=timeout,
                        overwrite=True,
                    )
                    self._tasks[task_id]["stage"] = "uploading"
                    await asyncio.to_thread(
                        self.upload, build_dir, token=token, environment=environment, community_id=community_id,
                        hfh_repo_id=hfh_repo_id,
                    )
                    self._tasks[task_id]["stage"] = "releasing"
                    record = await asyncio.to_thread(self.release, build_dir, token=token)
                    await asyncio.to_thread(self.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)
                    self._tasks[task_id] = {
                        "status": "done", "stage": "done", "pid": record.get("pid"), "record_url": record.get("record_url"),
                        "output_dir": str(input_dir if output_mode == "passthrough" else output_dir), "error": None,
                    }
            except Exception as exc:
                self._tasks[task_id] = {
                    "status": "error", "stage": self._tasks[task_id]["stage"],
                    "pid": None, "record_url": None, "output_dir": None, "error": str(exc),
                }

        background.start(_run(), self._running)
        return task_id

    def publish_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``B2ShareService.publish_status``."""
        return self._tasks.get(task_id)
