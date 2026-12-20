"""The contract of the publication on B2SHARE, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional, Protocol

from wildintel_publisher.shared.environment import Environment
from wildintel_publisher.shared.documents import Document


class RecordLimits(Protocol):
    """The limits of a record, from the settings.

    Attributes:
        max_record_size_gb: The whole record; None for no limit.
        max_files: How many files; None for no limit.
        max_file_size_gb: Each file; None for no limit.
    """

    max_record_size_gb: float | None
    max_files: int | None
    max_file_size_gb: float | None


class B2ShareService(ABC):
    """The contract of the module: preparing, uploading and submitting a record on B2SHARE, and writing its PID."""
    @abstractmethod
    def connection_defaults(self) -> Document:
        """The defaults of the settings; of the token, only whether it is there.

        Returns:
            ``environment``, ``community_id``, ``community_id_by_environment``, ``output_dir``, ``version``, ``timeout``, ``has_token`` and ``has_token_by_environment``.

        Example::

            b2share.connection_defaults()["environment"]
        """

    @abstractmethod
    def resolve_token(self, token: str | None, environment: str | None = None) -> str:
        """The token to use: the given one, else ``B2SHARE_TOKEN``, else the saved one of the environment.

        Args:
            token: The token given, if any.
            environment: ``sandbox`` or ``production``.

        Returns:
            The token.

        Raises:
            MissingCredentials: There is none.

        Example::

            token = b2share.resolve_token(None, "sandbox")
        """

    @abstractmethod
    def save_config(self, environment: Environment | None, community_id: str | None, token: str | None) -> None:
        """Saves what is given, under the environment given or configured.

        Args:
            environment: ``sandbox`` or ``production``.
            community_id: The community.
            token: The B2SHARE token.

        Example::

            b2share.save_config("sandbox", None, token)
        """

    @abstractmethod
    def test_token(self, token: str, environment: str) -> Document:
        """Tries a token.

        Args:
            token: The B2SHARE token.
            environment: ``sandbox`` or ``production``.

        Returns:
            ``{"ok": True}``.

        Raises:
            BadCredentials: B2SHARE rejects it.
            RepositoryError: Any other answer.

        Example::

            b2share.test_token(token, "sandbox")
        """

    @abstractmethod
    def search_records(self, environment: str, token: str, query: str | None = None) -> list[Document]:
        """The published records of a token, the latest version of each.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            query: What to search for.

        Returns:
            ``id``, ``title``, ``version`` and ``published`` for each.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            b2share.search_records("sandbox", token)
        """

    @abstractmethod
    def download_draft_files(self, *, environment: str, record_id: str, token: str, target_dir: Path) -> Path:
        """Downloads the files of a draft not yet published, which the published address does not answer for.

        Args:
            environment: ``sandbox`` or ``production``.
            record_id: The record.
            token: The B2SHARE token.
            target_dir: Where to.

        Returns:
            ``target_dir``.

        Raises:
            RepositoryError: The draft cannot be read.

        Example::

            b2share.download_draft_files(environment="sandbox", record_id=rid, token=token, target_dir=out)
        """

    @abstractmethod
    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: RecordLimits, hfh_repo_id: Optional[str] = None,
        self_contained: Optional[bool] = None, version: str = "1.0", image_timeout: int = 60, overwrite: bool = False,
        fit_archive_size: bool = True, max_zip_bytes: Optional[int] = None, min_image_edge: int = 640,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """Builds the record of a product. The three ways for the media, the shrinking of images and what is refused are those of ``ZenodoService.prepare``; the limit of a file is B2SHARE's.

        Args:
            input_dir: The folder of the product, with its metadata.json.
            output_dir: The folder of the record.
            metadata: The limits of the record.
            hfh_repo_id: A dataset on Hugging Face Hub with the images.
            self_contained: Whether the record holds the images; None to decide by the type.
            version: The version, if metadata.json says none.
            image_timeout: Seconds to wait for each image.
            overwrite: Whether a folder with content is replaced.
            fit_archive_size: Shrink the images to fit.
            max_zip_bytes: The limit of the zip.
            min_image_edge: No image is shrunk below this.
            media_dir: Where the local images are, when not in ``input_dir``.
            media_cache_dir: Where downloaded images are kept.

        Returns:
            ``output_dir``.

        Raises:
            NotPrepared: There is no ``input_dir``.
            LimitExceeded: The record is over a limit.
            RuntimeError: There is no metadata.json, the folder has content and ``overwrite`` is False, or the product does not validate.

        Example::

            b2share.prepare(input_dir=product, output_dir=record, metadata=settings.B2SHARE)
        """

    @abstractmethod
    def write_readme(
        self, export_dir: Path, version: str, product_type: str, *, self_contained: bool, title: str, description: str,
        license_id: str, authors: list[Document], date_released: str, hfh_repo_id: Optional[str], homepage: Optional[str] = None,
        publisher: Optional[Document] = None, copyright_holders: Optional[list[str]] = None,
    ) -> Path:
        """Writes the README of a record.

        Args:
            export_dir: The record.
            version: The version.
            product_type: The type of the product.
            self_contained: Whether the record holds the images.
            title: The title.
            description: The description.
            license_id: The license.
            authors: The authors.
            date_released: ``YYYY-MM-DD``.
            hfh_repo_id: The dataset on the Hub, if any.
            homepage: The page of the product.
            publisher: The publisher, if any.
            copyright_holders: The rights holders.

        Returns:
            The README.md written.

        Example::

            b2share.write_readme(record, "1.0", "yolo", self_contained=True, title=t, description=d, license_id="CC-BY-4.0", authors=a, date_released="2026-12-01", hfh_repo_id=None)
        """

    @abstractmethod
    def upload(
        self, output_dir: Path, *, token: str, environment: str, community_id: str, hfh_repo_id: Optional[str],
        existing_record_id: Optional[str] = None,
    ) -> Document:
        """Creates or reuses a draft and uploads the record, without submitting it.

        The draft of b2share_record.json is reused if there is one, and what it already holds is not sent again; else ``existing_record_id`` makes a linked new version of that published record; else a new draft is made, which asks to join the community. A DOI is reserved before uploading so that CITATION.cff and README.md carry it; if that fails, ``release`` gets it later.

        Args:
            output_dir: The folder of the record.
            token: The B2SHARE token.
            environment: ``sandbox`` or ``production``.
            community_id: The community, for a new draft.
            hfh_repo_id: The dataset the record is identical to.
            existing_record_id: A published record to make a new version of.

        Returns:
            The local record: ``record_id``, ``environment``, ``pid``, ``pid_kind``, ``record_url`` and ``published``.

        Raises:
            AlreadyPublished: The record of the folder is published.
            RepositoryError: A call to B2SHARE fails (other than reserving the DOI).

        Example::

            b2share.upload(record, token=token, environment="sandbox", community_id=cid, hfh_repo_id=None)
        """

    @abstractmethod
    def release(self, output_dir: Path, *, token: str) -> Document:
        """Submits the draft of a folder for the review of the community, and writes its PID if there is one already. There is no publishing without that review, so the PID may come later: ``sync_pid`` reads it then.

        Args:
            output_dir: The folder of the record.
            token: The B2SHARE token.

        Returns:
            The local record.

        Raises:
            NotPrepared: There is no b2share_record.json.
            RepositoryError: The submission fails.

        Example::

            b2share.release(record, token=token)
        """

    @abstractmethod
    def record_environment(self, output_dir: Path) -> str:
        """The environment a record was uploaded to: what its token is picked by.

        Args:
            output_dir: The folder of the record.

        Returns:
            ``sandbox`` or ``production``.

        Raises:
            NotPrepared: There is no b2share_record.json.

        Example::

            b2share.record_environment(record)
        """

    @abstractmethod
    def cite_pid(self, citation_path: Path, *, pid: str, pid_kind: Optional[str], record_url: Optional[str]) -> None:
        """Writes a B2SHARE DOI or PID in a CITATION.cff: the main one if it is a DOI and there is none, else one more of its identifiers.

        Args:
            citation_path: The CITATION.cff.
            pid: The PID.
            pid_kind: ``doi``, ``epic`` or None.
            record_url: The page of the record.

        Example::

            b2share.cite_pid(citation, pid=pid, pid_kind="doi", record_url=url)
        """

    @abstractmethod
    def sync_pid(self, *, b2share_output_dir: Path, hfh_output_dir: Path) -> Optional[str]:
        """Writes the PID in an export of Hugging Face Hub, locally.

        Args:
            b2share_output_dir: Where b2share_record.json is.
            hfh_output_dir: The export.

        Returns:
            The PID; None if there is none yet, and nothing is written.

        Raises:
            NotPrepared: There is no record, or the export has no CITATION.cff.

        Example::

            b2share.sync_pid(b2share_output_dir=record, hfh_output_dir=export)
        """

    @abstractmethod
    def publish_pid_to_hfh(self, *, environment: str, record_id: str, token: str, hfh_repo_id: str, hfh_token: str) -> Document:
        """Writes the PID in a dataset on Hugging Face Hub itself, reading it from the record. While a moderator has not approved it there is none, and nothing is uploaded.

        Args:
            environment: ``sandbox`` or ``production``.
            record_id: The record.
            token: The B2SHARE token.
            hfh_repo_id: The dataset on the Hub.
            hfh_token: Its token.

        Returns:
            ``pid`` (None if not there yet) and ``repo_url``.

        Raises:
            NotPrepared: The dataset has no CITATION.cff.
            RepositoryError: The record cannot be read.

        Example::

            b2share.publish_pid_to_hfh(environment="sandbox", record_id=rid, token=token, hfh_repo_id="org/d", hfh_token=hf)
        """

    @abstractmethod
    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """Copies what the folder of the user gets: the files of the product with the changes of the publication, and b2share_record.json.

        Args:
            output_dir: The record.
            target_dir: The folder of the user.

        Returns:
            ``target_dir``.

        Example::

            b2share.copy_prepared_output(output_dir=record, target_dir=out)
        """

    @abstractmethod
    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, mirror_images: bool,
        hfh_repo_id: str | None, environment: str, community_id: str, token: str, output_mode: str = "prepared",
    ) -> str:
        """Prepares, uploads and submits in the background; needs a running event loop. Everything is built in a scratch folder.

        Args:
            input_dir: The folder of the product.
            output_dir: The folder of the user; that of the settings if None.
            version: The version, if metadata.json says none.
            timeout: Seconds for each image.
            mirror_images: Whether the record is self-contained.
            hfh_repo_id: A dataset on the Hub with the images.
            environment: ``sandbox`` or ``production``.
            community_id: The community.
            token: The B2SHARE token.
            output_mode: ``passthrough`` leaves ``input_dir`` as the folder the next repository reads from.

        Returns:
            The id of the task.

        Example::

            task_id = b2share.start_publish(input_dir=p, output_dir=None, version="1.0", timeout=60, mirror_images=True, hfh_repo_id=None, environment="sandbox", community_id=cid, token=token)
        """

    @abstractmethod
    def publish_status(self, task_id: str) -> Document | None:
        """The state of a publication.

        Args:
            task_id: The task.

        Returns:
            ``status``, ``stage``, ``pid``, ``record_url``, ``output_dir`` and ``error``; None for an unknown task.

        Example::

            b2share.publish_status(task_id)["stage"]
        """


class B2ShareApi(ABC):
    """B2SHARE's API (InvenioRDM). The token goes in a header."""

    @abstractmethod
    def token_status(self, environment: str, token: str) -> int:
        """Tries a token.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.

        Returns:
            The status of the answer; 200 if it is good.

        Raises:
            RepositoryError: B2SHARE does not answer.

        Example::

            api.token_status("sandbox", token)
        """

    @abstractmethod
    def create_draft(self, environment: str, token: str, body: Document) -> Document:
        """Creates a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            body: The record.

        Returns:
            The draft.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.create_draft("sandbox", token, body)["id"]
        """

    @abstractmethod
    def request_review(self, environment: str, token: str, record_id: str, community_id: str) -> None:
        """Says which community a draft asks to join; B2SHARE always needs one.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.
            community_id: The community.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.request_review("sandbox", token, rid, cid)
        """

    @abstractmethod
    def reserve_doi(self, environment: str, token: str, record_id: str) -> Optional[str]:
        """Reserves a DOI for a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.

        Returns:
            The DOI, or None.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.reserve_doi("sandbox", token, rid)
        """

    @abstractmethod
    def new_version(self, environment: str, token: str, record_id: str) -> Document:
        """The draft of a new version, linked to a published record; it has no files.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.

        Returns:
            The draft.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.new_version("sandbox", token, rid)
        """

    @abstractmethod
    def update_draft(self, environment: str, token: str, record_id: str, body: Document) -> Document:
        """Replaces a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.
            body: The record.

        Returns:
            The draft.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.update_draft("sandbox", token, rid, body)
        """

    @abstractmethod
    def get(self, environment: str, token: str, record_id: str, draft: bool = False) -> Document:
        """A record.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.
            draft: Read its draft instead of the published one.

        Returns:
            It.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.get("sandbox", token, rid, draft=True)
        """

    @abstractmethod
    def delete_file(self, environment: str, token: str, record_id: str, name: str) -> None:
        """Removes a file of a draft, so that another of its name can be sent.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.
            name: The file.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.delete_file("sandbox", token, rid, "CITATION.cff")
        """

    @abstractmethod
    def upload_file(self, environment: str, token: str, record_id: str, path: Path) -> None:
        """Uploads a file to a draft, under its own name.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.
            path: The file.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.upload_file("sandbox", token, rid, path)
        """

    @abstractmethod
    def submit_for_review(self, environment: str, token: str, record_id: str) -> None:
        """Submits a draft for the review of its community.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.submit_for_review("sandbox", token, rid)
        """

    @abstractmethod
    def published(self, environment: str, token: str, query: str | None) -> list[Document]:
        """The published records of a token, every version.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            query: What to search for.

        Returns:
            The records.

        Raises:
            RepositoryError: B2SHARE answers with an error.

        Example::

            api.published("sandbox", token, None)
        """

    @abstractmethod
    def download_draft_files(self, environment: str, token: str, record_id: str, names: set[str], target_dir: Path) -> None:
        """Downloads some files of a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The B2SHARE token.
            record_id: The record.
            names: The files.
            target_dir: Where to; created if needed.

        Raises:
            RepositoryError: A download answers with an error.

        Example::

            api.download_draft_files("sandbox", token, rid, {"README.md"}, out)
        """


class B2ShareConfig(ABC):
    """What the module takes from the settings and the environment."""
    @abstractmethod
    def environment(self) -> Environment:
        """The environment configured.

        Returns:
            It.

        Example::

            config.environment()
        """

    @abstractmethod
    def value(self, field: str, environment: str | None = None) -> str | None:
        """A value saved for an environment.

        Args:
            field: ``token`` or ``community_id``.
            environment: The environment; the configured one if None.

        Returns:
            It, or None.

        Example::

            config.value("token", "sandbox")
        """

    @abstractmethod
    def environment_token(self) -> str | None:
        """The token of ``B2SHARE_TOKEN``.

        Returns:
            It, or None.

        Example::

            config.environment_token()
        """

    @abstractmethod
    def output_dir(self) -> Path:
        """The folder of the user for what is published here.

        Returns:
            The folder.

        Example::

            config.output_dir()
        """

    @abstractmethod
    def limits(self) -> RecordLimits:
        """The limits of a record.

        Returns:
            Them.

        Example::

            config.limits().max_files
        """

    @abstractmethod
    def save(self, environment: Environment | None, community_id: str | None, token: str | None) -> None:
        """Saves what is given, leaving the rest of the settings.

        Args:
            environment: ``sandbox`` or ``production``.
            community_id: The community.
            token: The B2SHARE token.

        Example::

            config.save("sandbox", None, token)
        """
