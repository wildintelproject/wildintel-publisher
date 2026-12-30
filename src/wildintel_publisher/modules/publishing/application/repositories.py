"""What each repository does in a run, behind one interface, so that the run treats them all alike.

The blocking work of a repository's service is done in a thread, so that the app goes on answering while it publishes. In
a dry run only the calls that reach the network are replaced, by the made-up records of `domain/plan.py`: preparing the
files is local and always real, which gives the crossing of DOIs real files to work with."""
from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from wildintel_publisher.modules.products.domain.ports import CitationTexts
from wildintel_publisher.modules.repositories.b2share.domain import record as b2share_record
from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareService, RecordLimits as B2ShareLimits
from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.repositories.hfh.domain import repository as hfh_repository
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP
from wildintel_publisher.modules.products.domain.homepage import hfh_repo_id_of
from wildintel_publisher.modules.products.domain.hub import MODEL, hub_kind
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.application.session_files import SessionFiles
from wildintel_publisher.modules.publishing.domain.plan import (
    DEFAULT_TIMEOUT,
    dry_run_b2share_record,
    dry_run_hfh_url,
    dry_run_id,
    dry_run_zenodo_record,
)
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles
from wildintel_publisher.modules.repositories.zenodo.domain import deposit as zenodo_deposit
from wildintel_publisher.modules.repositories.zenodo.domain.ports import ZenodoService, RecordLimits as ZenodoLimits
from wildintel_publisher.shared.errors import NotAccepted


@dataclass(frozen=True)
class Upload:
    """What a repository is given to prepare and upload its files.

    Attributes:
        input_dir: The product, as the previous repository of the chain hands it on.
        build_dir: Where this repository prepares its files, inside the session.
        metadata: What this repository takes of the settings; None if nothing.
        status: The state of this repository in the task, which is updated while working.
        dry_run: Whether nothing reaches the network.
        media_dir: Where the local images really are; only for the first repository.
        media_cache_dir: Where each image is kept once got, for all the repositories of the run.
    """

    input_dir: Path
    build_dir: Path
    metadata: CitationTexts | ZenodoLimits | B2ShareLimits | None
    status: dict
    dry_run: bool
    media_dir: Path | None = None
    media_cache_dir: Path | None = None


class RepositorySteps(ABC):
    """The steps of a run in one repository.

    Attributes:
        keeps_files: Whether it holds a copy of the product. One that does not takes no part in the chain of inputs nor in
            the crossing of DOIs.
    """

    keeps_files = True

    @abstractmethod
    async def upload(self, cfg: dict, upload: Upload) -> None:
        """Prepares the files of this repository and uploads them, without releasing them.

        Args:
            cfg: The configuration of the repository.
            upload: What it is given.
        """

    async def reupload(self, cfg: dict, *, build_dir: Path) -> None:
        """Uploads again, to the same draft or repository, files that have been patched. By default, nothing.

        Args:
            cfg: The configuration of the repository.
            build_dir: Its build folder.
        """

    async def release(
        self, cfg: dict, *, session_dir: Path, build_dir: Path, status: dict, dry_run: bool, save: Callable[[], None],
    ) -> None:
        """Publishes what was uploaded, which cannot be undone. By default, nothing.

        Args:
            cfg: The configuration of the repository.
            session_dir: The folder of the session.
            build_dir: Its build folder.
            status: Its state, updated with what is released.
            dry_run: Whether nothing is published.
            save: Writes the session, with what ``status`` holds now.
        """

    async def copy_output(self, *, build_dir: Path, output_dir: Path) -> None:
        """Copies the product's own files, as published, to the folder the user chose. By default, nothing.

        Args:
            build_dir: Its build folder.
            output_dir: The folder.
        """

    async def download(self, cfg: dict, *, session_dir: Path, build_dir: Path, target_dir: Path) -> None:
        """Gets back what was uploaded and is not released yet. By default, nothing.

        Args:
            cfg: The configuration of the repository.
            session_dir: The folder of the session.
            build_dir: Its build folder.
            target_dir: Where to put them.
        """


class HfhSteps(RepositorySteps):
    """Hugging Face Hub: released by tagging the version and making the dataset public if asked."""

    def __init__(self, hfh: HFHService, session: SessionFiles) -> None:
        """Sets up the steps.

        Args:
            hfh: Hugging Face Hub.
            session: The files of the session.
        """
        self._hfh, self._session = hfh, session

    @staticmethod
    def _kind(cfg: dict) -> dict:
        """What the calls that only get a repository's id are told, so that they look among the right ones.

        Args:
            cfg: The configuration of the repository.

        Returns:
            The type of product for an AI model; nothing for the rest, which are datasets, the default.
        """
        product_type = cfg.get("product_type")
        return {"product_type": product_type} if hub_kind(product_type) == MODEL else {}

    async def upload(self, cfg: dict, upload: Upload) -> None:
        """See ``RepositorySteps.upload``."""
        upload.status["stage"] = "preparing"
        await asyncio.to_thread(
            self._hfh.prepare, input_dir=upload.input_dir, output_dir=upload.build_dir, metadata=cast(CitationTexts, upload.metadata),
            version=cfg.get("version") or hfh_repository.DEFAULT_VERSION,
            image_timeout=cfg.get("timeout") or DEFAULT_TIMEOUT, overwrite=True, mirror_images=cfg["mirror_images"],
            media_dir=upload.media_dir, media_cache_dir=upload.media_cache_dir,
        )
        upload.status["stage"] = "uploading"
        if upload.dry_run:
            upload.status["repo_url"] = dry_run_hfh_url(cfg)
        else:
            upload.status["repo_url"] = await self._push(cfg, upload.build_dir)

    async def _push(self, cfg: dict, build_dir: Path) -> str:
        """Uploads a build folder to the dataset.

        Args:
            cfg: The configuration of the repository.
            build_dir: Its build folder.

        Returns:
            Its address.
        """
        return await asyncio.to_thread(
            self._hfh.upload, build_dir, repo_id=cfg["repo_id"], token=cfg["token"], private=cfg["private"],
            mirror_images=cfg["mirror_images"],
        )

    async def reupload(self, cfg: dict, *, build_dir: Path) -> None:
        """See ``RepositorySteps.reupload``."""
        await self._push(cfg, build_dir)

    async def release(
        self, cfg: dict, *, session_dir: Path, build_dir: Path, status: dict, dry_run: bool, save: Callable[[], None],
    ) -> None:
        """See ``RepositorySteps.release``: tags the version and releases the dataset."""
        if dry_run:
            return
        version = await asyncio.to_thread(self._session.read_hfh_version, build_dir, session_dir)
        # Tagged once: a tag that is there is refused, so resuming after what follows failed must not make it again. Written
        # down at once, for a process that dies here.
        if status.get("tagged") != version:
            await asyncio.to_thread(
                self._hfh.tag_release, repo_id=cfg["repo_id"], token=cfg["token"], version=version, **self._kind(cfg),
            )
            status["tagged"] = version
            save()
        await asyncio.to_thread(
            self._hfh.release, repo_id=cfg["repo_id"], token=cfg["token"], dry_run=False, verify_only=False,
            **self._kind(cfg),
        )

    async def copy_output(self, *, build_dir: Path, output_dir: Path) -> None:
        """See ``RepositorySteps.copy_output``."""
        await asyncio.to_thread(self._hfh.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)

    async def download(self, cfg: dict, *, session_dir: Path, build_dir: Path, target_dir: Path) -> None:
        # The files are already on the default branch, tagged or not: the repository's id is enough.
        """See ``RepositorySteps.download``: the files are on the default branch, tagged or not."""
        await asyncio.to_thread(
            self._hfh.download_repo, repo_id=cfg["repo_id"], token=cfg["token"], target_dir=target_dir,
            **self._kind(cfg),
        )


class RecordSteps(RepositorySteps):
    """What Zenodo and B2SHARE share: a record that reserves an identifier on upload and is released later.

    Releasing needs only that record, not the files, so it is done on a small copy of it kept in the session; the released
    record then replaces the one in the user's output folder, which still says it is not published.
    """

    # The name of the repository, and its rules (domain module).
    name: str
    rules: Any

    def __init__(self, service: Any, session: SessionFiles, files: PublicationFiles, export: ProductExport) -> None:
        """Sets up the steps.

        Args:
            service: The service of the repository.
            session: The files of the session.
            files: The folders of a run.
            export: The files of an export.
        """
        self._service, self._session, self._files, self._export = service, session, files, export

    def _hfh_repo_id_of_input(self, input_dir: Path) -> str | None:
        """The Hugging Face dataset the homepage of the input points to.

        Args:
            input_dir: The input.

        Returns:
            Its id, or None.
        """
        try:
            meta = self._export.metadata(input_dir)
        except Exception:
            return None
        return hfh_repo_id_of(meta.get("homepage"))

    @abstractmethod
    def _made_up_record(self, cfg: dict) -> dict:
        """The record of a dry run.

        Args:
            cfg: The configuration of the repository.

        Returns:
            It.
        """

    @abstractmethod
    async def _push(self, cfg: dict, build_dir: Path, *, hfh_repo_id: str | None, first: bool) -> None:
        """Uploads the files.

        Args:
            cfg: The configuration of the repository.
            build_dir: Its build folder.
            hfh_repo_id: A dataset of Hugging Face to link to.
            first: False when uploading again to the draft made before.
        """

    @abstractmethod
    def _identifier(self, record: dict) -> dict:
        """What of a released record the state of the repository shows.

        Args:
            record: The record.

        Returns:
            Its DOI or PID.
        """

    async def upload(self, cfg: dict, upload: Upload) -> None:
        """See ``RepositorySteps.upload``."""
        hfh_repo_id = cfg.get("hfh_repo_id")
        if hfh_repo_id is None and not cfg["mirror_images"]:
            hfh_repo_id = await asyncio.to_thread(self._hfh_repo_id_of_input, upload.input_dir)
            cfg["hfh_repo_id"] = hfh_repo_id  # remembered for the second upload
        upload.status["stage"] = "preparing"
        max_zip_file = cfg.get("max_zip_file")
        await asyncio.to_thread(
            self._service.prepare, input_dir=upload.input_dir, output_dir=upload.build_dir,
            metadata=upload.metadata, hfh_repo_id=hfh_repo_id,
            self_contained=cfg["mirror_images"], version=cfg.get("version") or self.rules.DEFAULT_VERSION,
            image_timeout=cfg.get("timeout") or DEFAULT_TIMEOUT, overwrite=True,
            fit_archive_size=cfg.get("fit_archive_size", True),
            max_zip_bytes=round(max_zip_file * 1024 ** 3) if max_zip_file else None,
            min_image_edge=cfg.get("min_image_edge") or self.rules.DEFAULT_MIN_IMAGE_EDGE,
            media_dir=upload.media_dir, media_cache_dir=upload.media_cache_dir,
        )
        upload.status["stage"] = "uploading"
        if upload.dry_run:
            self._files.write_json(upload.build_dir / self.rules.RECORD_FILENAME, self._made_up_record(cfg))
        else:
            await self._push(cfg, upload.build_dir, hfh_repo_id=hfh_repo_id, first=True)

    async def reupload(self, cfg: dict, *, build_dir: Path) -> None:
        """See ``RepositorySteps.reupload``."""
        await self._push(cfg, build_dir, hfh_repo_id=cfg.get("hfh_repo_id"), first=False)

    async def release(
        self, cfg: dict, *, session_dir: Path, build_dir: Path, status: dict, dry_run: bool, save: Callable[[], None],
    ) -> None:
        """See ``RepositorySteps.release``. The released record replaces the one of the output folder."""
        lock_dir = await asyncio.to_thread(self._session.lock_dir, cfg, session_dir=session_dir, build_dir=build_dir)
        record_path = lock_dir / self.rules.RECORD_FILENAME
        if dry_run:
            # The identifier reserved on upload does not change on release: only the record says it is published.
            record = {**self._files.read_json(record_path), "published": True}
            self._files.write_json(record_path, record)
        else:
            record = await asyncio.to_thread(self._service.release, lock_dir, token=cfg["token"])
        status.update(self._identifier(record))
        status["repo_url"] = record.get("record_url")
        self._session.capture_record(session_dir, self.name, lock_dir)
        if (
            cfg.get("output_dir") and self._files.is_directory(Path(cfg["output_dir"]))
            and not (dry_run and self._session.holds_real_record(Path(cfg["output_dir"])))
        ):
            self._files.copy(record_path, Path(cfg["output_dir"]) / record_path.name)

    async def copy_output(self, *, build_dir: Path, output_dir: Path) -> None:
        """See ``RepositorySteps.copy_output``."""
        await asyncio.to_thread(self._service.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)


class ZenodoSteps(RecordSteps):
    """Zenodo: a deposition, whose DOI is reserved on upload."""

    name = "zenodo"
    rules = zenodo_deposit

    def __init__(self, zenodo: ZenodoService, session: SessionFiles, files: PublicationFiles, export: ProductExport) -> None:
        """Sets up the steps. See ``RecordSteps``.

        Args:
            zenodo: The service.
            session: The files of the session.
            files: The folders of a run.
            export: The files of an export.
        """
        super().__init__(zenodo, session, files, export)

    def _made_up_record(self, cfg: dict) -> dict:
        """See ``RecordSteps._made_up_record``."""
        return dry_run_zenodo_record(cfg)

    async def _push(self, cfg: dict, build_dir: Path, *, hfh_repo_id: str | None, first: bool) -> None:
        """See ``RecordSteps._push``."""
        extra = {"existing_deposition_id": cfg.get("existing_deposition_id")} if first else {}
        await asyncio.to_thread(
            self._service.upload, build_dir, token=cfg["token"], environment=cfg["environment"],
            communities=cfg.get("communities"), hfh_repo_id=hfh_repo_id or cfg.get("related_hfh_repo_id"), **extra,
        )

    def _identifier(self, record: dict) -> dict:
        """See ``RecordSteps._identifier``."""
        return {"doi": record.get("doi")}

    async def download(self, cfg: dict, *, session_dir: Path, build_dir: Path, target_dir: Path) -> None:
        """See ``RepositorySteps.download``."""
        record = self._session.read_record(session_dir, self.name, build_dir)
        await asyncio.to_thread(
            self._service.download_files, environment=cfg["environment"], deposition_id=record["deposition_id"],
            token=cfg["token"], target_dir=target_dir,
        )


class B2ShareSteps(RecordSteps):
    """B2SHARE: a draft record, which may reserve its identifier on upload."""

    name = "b2share"
    rules = b2share_record

    def __init__(self, b2share: B2ShareService, session: SessionFiles, files: PublicationFiles, export: ProductExport) -> None:
        """Sets up the steps. See ``RecordSteps``.

        Args:
            b2share: The service.
            session: The files of the session.
            files: The folders of a run.
            export: The files of an export.
        """
        super().__init__(b2share, session, files, export)

    def _made_up_record(self, cfg: dict) -> dict:
        """See ``RecordSteps._made_up_record``."""
        return dry_run_b2share_record(cfg)

    async def _push(self, cfg: dict, build_dir: Path, *, hfh_repo_id: str | None, first: bool) -> None:
        """See ``RecordSteps._push``."""
        extra = {"existing_record_id": cfg.get("existing_record_id")} if first else {}
        await asyncio.to_thread(
            self._service.upload, build_dir, token=cfg["token"], environment=cfg["environment"],
            community_id=cfg["community_id"], hfh_repo_id=hfh_repo_id or cfg.get("related_hfh_repo_id"), **extra,
        )

    def _identifier(self, record: dict) -> dict:
        """See ``RecordSteps._identifier``."""
        return {"pid": record.get("pid")}

    async def download(self, cfg: dict, *, session_dir: Path, build_dir: Path, target_dir: Path) -> None:
        # The draft's own address: the one of published records does not serve a draft.
        """See ``RepositorySteps.download``. It is read from the address of the draft: that of published records does not serve one."""
        record = self._session.read_record(session_dir, self.name, build_dir)
        await asyncio.to_thread(
            self._service.download_draft_files, environment=cfg["environment"], record_id=record["record_id"],
            token=cfg["token"], target_dir=target_dir,
        )


class GbifSteps(RepositorySteps):
    """GBIF hosts no files: it registers a dataset whose endpoint points at a Camtrap DP published elsewhere.

    It registers on its turn of the upload phase, not on release, so that the DOI GBIF may give is known when the DOIs are
    crossed. It has nothing to release.
    """

    keeps_files = False

    def __init__(self, gbif: GBIFService, export: ProductExport) -> None:
        """Sets up the steps.

        Args:
            gbif: GBIF.
            export: The files of an export.
        """
        self._gbif, self._export = gbif, export

    async def upload(self, cfg: dict, upload: Upload) -> None:
        """See ``RepositorySteps.upload``: registers the dataset."""
        await self.register(cfg, input_dir=upload.input_dir, status=upload.status, dry_run=upload.dry_run)

    async def register(self, cfg: dict, *, input_dir: Path, status: dict, dry_run: bool) -> None:
        """Creates or updates the dataset, pointing its endpoint at ``cfg["archive_url"]``.

        Calling it again updates the same dataset: GBIF's service keeps its key in ``cfg["output_dir"]``.

        Args:
            cfg: The configuration of the repository.
            input_dir: The product, for its metadata.
            status: Its state, updated with the address and DOI.
            dry_run: Whether nothing is registered.

        Raises:
            NotAccepted: the product is not a Camtrap DP.
        """
        if dry_run:
            dataset_key = cfg.get("dataset_key") or f"dry-run-{dry_run_id()}"
            host = "www.gbif.org" if (cfg.get("environment") or "sandbox") == "production" else "registry.gbif-test.org"
            status["repo_url"] = f"https://{host}/dataset/{dataset_key}"
            return
        meta = await asyncio.to_thread(self._export.metadata, input_dir)
        if meta.get("product_type") != CAMTRAPDP:
            raise NotAccepted(
                f"GBIF only accepts Camtrap DP (biodiversity occurrence data) — {input_dir} is a "
                f"{meta.get('product_type')!r} product."
            )
        license_info = meta.get("license") or {}
        record = await asyncio.to_thread(
            self._gbif.register,
            cfg["archive_url"], Path(cfg["output_dir"]),
            environment=cfg.get("environment") or "sandbox",
            publishing_organization_key=cfg.get("publishing_organization_key"),
            installation_key=cfg.get("installation_key"),
            username=cfg.get("username"), password=cfg.get("password"),
            title=meta["title"], description=meta["description"],
            license_url=license_info.get("url") or "",
            registry_language=cfg.get("registry_language") or "eng",
            homepage=meta.get("homepage"),
            dataset_key=cfg.get("dataset_key") or None,
        )
        status["repo_url"] = record.get("dataset_page_url")
        status["doi"] = record.get("doi")
