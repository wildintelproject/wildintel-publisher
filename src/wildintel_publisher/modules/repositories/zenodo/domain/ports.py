"""The contract of the publication on Zenodo, and what it needs."""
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


class ZenodoService(ABC):
    """The contract of the module: preparing, uploading and publishing a record on Zenodo, and writing its DOI."""
    @abstractmethod
    def connection_defaults(self) -> Document:
        """The defaults of the settings; of the token, only whether it is there.

        Returns:
            ``environment``, ``communities``, ``communities_by_environment``, ``output_dir``, ``version``, ``timeout``, ``has_token`` and ``has_token_by_environment``.

        Example::

            zenodo.connection_defaults()["environment"]
        """

    @abstractmethod
    def resolve_token(self, token: str | None, environment: str | None = None) -> str:
        """The token to use: the given one, else ``ZENODO_TOKEN``, else the saved one of the environment.

        Args:
            token: The token given, if any.
            environment: ``sandbox`` or ``production``.

        Returns:
            The token.

        Raises:
            MissingCredentials: There is none.

        Example::

            token = zenodo.resolve_token(None, "sandbox")
        """

    @abstractmethod
    def save_config(self, environment: Environment | None, communities: str | None, token: str | None) -> None:
        """Saves what is given, under the environment given or configured.

        Args:
            environment: ``sandbox`` or ``production``.
            communities: The communities.
            token: The Zenodo token.

        Example::

            zenodo.save_config("sandbox", None, token)
        """

    @abstractmethod
    def test_token(self, token: str, environment: str) -> Document:
        """Tries a token.

        Args:
            token: The Zenodo token.
            environment: ``sandbox`` or ``production``.

        Returns:
            ``{"ok": True}``.

        Raises:
            BadCredentials: Zenodo rejects it.
            RepositoryError: Any other answer.

        Example::

            zenodo.test_token(token, "sandbox")
        """

    @abstractmethod
    def search_depositions(self, environment: str, token: str, query: str | None = None) -> list[Document]:
        """The published depositions of a token, the latest version of each.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            query: What to search for.

        Returns:
            ``id``, ``title``, ``version`` and ``published`` for each.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            zenodo.search_depositions("sandbox", token)
        """

    @abstractmethod
    def download_files(self, *, environment: str, deposition_id: int, token: str, target_dir: Path) -> Path:
        """Downloads the files of a deposition.

        Args:
            environment: ``sandbox`` or ``production``.
            deposition_id: The deposition.
            token: The Zenodo token.
            target_dir: Where to.

        Returns:
            ``target_dir``.

        Raises:
            RepositoryError: The deposition cannot be read.

        Example::

            zenodo.download_files(environment="sandbox", deposition_id=1, token=token, target_dir=out)
        """

    @abstractmethod
    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: RecordLimits, hfh_repo_id: Optional[str] = None,
        self_contained: Optional[bool] = None, version: str = "1.0", image_timeout: int = 60, overwrite: bool = False,
        fit_archive_size: bool = True, max_zip_bytes: Optional[int] = None, min_image_edge: int = 640,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """Builds the record of a product.

        The media go one of three ways: ``self_contained`` puts them in the zip of the record (it wins over ``hfh_repo_id``); ``hfh_repo_id`` alone points them to that Hugging Face dataset; neither leaves the references as they came. A self-contained Camtrap DP has its images shrunk if together they threaten to pass the limit of a file.

        Args:
            input_dir: The folder of the product, with its metadata.json.
            output_dir: The folder of the record.
            metadata: The limits of the record.
            hfh_repo_id: A dataset on Hugging Face Hub with the images.
            self_contained: None: yes for a Camtrap DP without ``hfh_repo_id``, no for other types. Some types are always self-contained.
            version: The version, if metadata.json says none.
            image_timeout: Seconds to wait for each image.
            overwrite: Whether a folder with content is replaced.
            fit_archive_size: Shrink the images to fit.
            max_zip_bytes: The limit of the zip; that of the settings, or Zenodo's, if None.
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

            zenodo.prepare(input_dir=product, output_dir=record, metadata=settings.ZENODO)
        """

    @abstractmethod
    def write_readme(
        self, export_dir: Path, version: str, product_type: str, *, title: str, description: str, license_id: str,
        authors: list[Document], date_released: str, hfh_repo_id: Optional[str], homepage: Optional[str] = None,
        self_contained: bool, publisher: Optional[Document] = None, copyright_holders: Optional[list[str]] = None,
    ) -> Path:
        """Writes the README of a record.

        Args:
            export_dir: The record.
            version: The version.
            product_type: The type of the product.
            title: The title.
            description: The description.
            license_id: The license.
            authors: The authors.
            date_released: ``YYYY-MM-DD``.
            hfh_repo_id: The dataset on the Hub, if any.
            homepage: The page of the product.
            self_contained: Whether the record holds the images.
            publisher: The publisher, if any.
            copyright_holders: The rights holders.

        Returns:
            The README.md written.

        Example::

            zenodo.write_readme(record, "1.0", "yolo", title=t, description=d, license_id="CC-BY-4.0", authors=a, date_released="2026-12-01", hfh_repo_id=None, self_contained=True)
        """

    @abstractmethod
    def upload(
        self, output_dir: Path, *, token: str, environment: str, communities: Optional[str], hfh_repo_id: Optional[str],
        existing_deposition_id: Optional[str] = None,
    ) -> Document:
        """Creates or reuses a deposition and uploads the record, without publishing.

        The deposition of zenodo_record.json is reused if there is one, and what it already holds is not sent again, so an interrupted upload resumes; else ``existing_deposition_id`` makes a linked new version of that published one, without its files; else a new one is created. The reserved DOI goes into CITATION.cff and README.md before they are uploaded (in the sandbox, never as the main identifier).

        Args:
            output_dir: The folder of the record.
            token: The Zenodo token.
            environment: ``sandbox`` or ``production``.
            communities: Their slugs, separated by commas.
            hfh_repo_id: The dataset the record supplements.
            existing_deposition_id: A published deposition to make a new version of.

        Returns:
            The local record: ``deposition_id``, ``environment``, ``doi``, ``record_url`` and ``published``.

        Raises:
            AlreadyPublished: The deposition of the record is published.
            RepositoryError: A call to Zenodo fails.

        Example::

            zenodo.upload(record, token=token, environment="sandbox", communities=None, hfh_repo_id=None)
        """

    @abstractmethod
    def release(self, output_dir: Path, *, token: str) -> Document:
        """Publishes the deposition of a record and writes its DOI in the citation. One already published is not published again.

        Args:
            output_dir: The folder of the record.
            token: The Zenodo token.

        Returns:
            The local record, published.

        Raises:
            NotPrepared: There is no zenodo_record.json.
            RepositoryError: The publication fails, or gives no DOI.

        Example::

            zenodo.release(record, token=token)
        """

    @abstractmethod
    def record_environment(self, output_dir: Path) -> str:
        """The environment a record was uploaded to: what its token is picked by.

        Args:
            output_dir: The folder of the record.

        Returns:
            ``sandbox`` or ``production``.

        Raises:
            NotPrepared: There is no zenodo_record.json.

        Example::

            zenodo.record_environment(record)
        """

    @abstractmethod
    def cite_doi(self, citation_path: Path, *, doi: str, record_url: str, environment: str) -> None:
        """Writes a Zenodo DOI in a CITATION.cff. A sandbox one goes only among the identifiers, marked as for testing, with a note.

        Args:
            citation_path: The CITATION.cff.
            doi: The DOI.
            record_url: The page of the record.
            environment: ``sandbox`` or ``production``.

        Example::

            zenodo.cite_doi(citation, doi=doi, record_url=url, environment="sandbox")
        """

    @abstractmethod
    def sync_doi(self, *, zenodo_output_dir: Path, hfh_output_dir: Path) -> str:
        """Writes the published DOI in an export of Hugging Face Hub, locally.

        Args:
            zenodo_output_dir: Where zenodo_record.json is.
            hfh_output_dir: The export.

        Returns:
            The DOI.

        Raises:
            NotPrepared: The deposition is not published, or the export has no CITATION.cff.

        Example::

            zenodo.sync_doi(zenodo_output_dir=record, hfh_output_dir=export)
        """

    @abstractmethod
    def publish_doi_to_hfh(self, *, environment: str, deposition_id: int, token: str, hfh_repo_id: str, hfh_token: str) -> Document:
        """Writes a published DOI in a dataset on Hugging Face Hub itself.

        The DOI is read from the deposition, not from a local folder: the publication may have been made from another computer.

        Args:
            environment: ``sandbox`` or ``production``.
            deposition_id: The deposition.
            token: The Zenodo token.
            hfh_repo_id: The dataset on the Hub.
            hfh_token: Its token.

        Returns:
            ``doi`` and ``repo_url``.

        Raises:
            NotPrepared: The deposition is not published, or the dataset has no CITATION.cff.
            RepositoryError: The deposition cannot be read.

        Example::

            zenodo.publish_doi_to_hfh(environment="sandbox", deposition_id=1, token=token, hfh_repo_id="org/d", hfh_token=hf)
        """

    @abstractmethod
    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """Copies what the folder of the user gets: the files of the product with the changes of the publication, and zenodo_record.json.

        Args:
            output_dir: The record.
            target_dir: The folder of the user.

        Returns:
            ``target_dir``.

        Example::

            zenodo.copy_prepared_output(output_dir=record, target_dir=out)
        """

    @abstractmethod
    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, mirror_images: bool,
        hfh_repo_id: str | None, environment: str, communities: str | None, token: str, output_mode: str = "prepared",
    ) -> str:
        """Prepares, uploads and publishes in the background; needs a running event loop. Everything is built in a scratch folder.

        Args:
            input_dir: The folder of the product.
            output_dir: The folder of the user; that of the settings if None.
            version: The version, if metadata.json says none.
            timeout: Seconds for each image.
            mirror_images: Whether the record is self-contained.
            hfh_repo_id: A dataset on the Hub with the images.
            environment: ``sandbox`` or ``production``.
            communities: The communities.
            token: The Zenodo token.
            output_mode: ``passthrough`` leaves ``input_dir`` as the folder the next repository reads from.

        Returns:
            The id of the task.

        Example::

            task_id = zenodo.start_publish(input_dir=p, output_dir=None, version="1.0", timeout=60, mirror_images=True, hfh_repo_id=None, environment="sandbox", communities=None, token=token)
        """

    @abstractmethod
    def publish_status(self, task_id: str) -> Document | None:
        """The state of a publication.

        Args:
            task_id: The task.

        Returns:
            ``status``, ``stage``, ``doi``, ``record_url``, ``output_dir`` and ``error``; None for an unknown task.

        Example::

            zenodo.publish_status(task_id)["stage"]
        """


class ZenodoApi(ABC):
    """Zenodo's API. The token goes in a header, never in the address."""

    @abstractmethod
    def token_status(self, environment: str, token: str) -> int:
        """Tries a token.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.

        Returns:
            The status of the answer; 200 if it is good.

        Raises:
            RepositoryError: Zenodo does not answer.

        Example::

            api.token_status("sandbox", token)
        """

    @abstractmethod
    def create(self, environment: str, token: str) -> Document:
        """Creates an empty deposition.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.

        Returns:
            The deposition.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.create("sandbox", token)["id"]
        """

    @abstractmethod
    def get(self, environment: str, token: str, deposition_id: int | str) -> Document:
        """A deposition.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            deposition_id: The deposition.

        Returns:
            It.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.get("sandbox", token, 1)
        """

    @abstractmethod
    def update_metadata(self, environment: str, token: str, deposition_id: int | str, metadata: Document) -> Document:
        """Replaces the metadata of a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            deposition_id: The deposition.
            metadata: The metadata.

        Returns:
            The deposition.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.update_metadata("sandbox", token, 1, metadata)
        """

    @abstractmethod
    def upload_file(self, bucket_url: str, token: str, path: Path) -> None:
        """Uploads a file to the bucket of a deposition, streamed from disk.

        Args:
            bucket_url: The ``links.bucket`` of the deposition.
            token: The Zenodo token.
            path: The file.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.upload_file(bucket, token, path)
        """

    @abstractmethod
    def set_default_preview(
        self, environment: str, token: str, deposition_id: int | str, filename: str | None, copyright_text: str | None = None,
    ) -> None:
        """Sets which file the page of a draft previews first, and its copyright. It must be called after the last change of metadata, which resets them.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            deposition_id: The deposition.
            filename: The file; None for none.
            copyright_text: The copyright, if any.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.set_default_preview("sandbox", token, 1, "README.md")
        """

    @abstractmethod
    def publish(self, environment: str, token: str, deposition_id: int | str) -> None:
        """Publishes a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            deposition_id: The deposition.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.publish("sandbox", token, 1)
        """

    @abstractmethod
    def new_version(self, environment: str, token: str, deposition_id: int | str) -> Document:
        """The draft of a new version, linked to a published deposition.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            deposition_id: The deposition.

        Returns:
            The draft.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.new_version("sandbox", token, 1)
        """

    @abstractmethod
    def delete_file(self, environment: str, token: str, deposition_id: int | str, file_id: str) -> None:
        """Removes a file of a draft.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            deposition_id: The deposition.
            file_id: The file.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.delete_file("sandbox", token, 1, file_id)
        """

    @abstractmethod
    def published(self, environment: str, token: str, query: str | None) -> list[Document]:
        """The published depositions of a token.

        Args:
            environment: ``sandbox`` or ``production``.
            token: The Zenodo token.
            query: What to search for.

        Returns:
            The depositions.

        Raises:
            RepositoryError: Zenodo answers with an error.

        Example::

            api.published("sandbox", token, None)
        """

    @abstractmethod
    def download_files(self, token: str, deposition: Document, target_dir: Path) -> None:
        """Downloads the files of a deposition.

        Args:
            token: The Zenodo token.
            deposition: The deposition.
            target_dir: Where to; created if needed.

        Raises:
            RepositoryError: A download answers with an error.

        Example::

            api.download_files(token, deposition, out)
        """


class ZenodoConfig(ABC):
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
            field: ``token`` or ``communities``.
            environment: The environment; the configured one if None.

        Returns:
            It, or None.

        Example::

            config.value("token", "sandbox")
        """

    @abstractmethod
    def environment_token(self) -> str | None:
        """The token of ``ZENODO_TOKEN``.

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
    def save(self, environment: Environment | None, communities: str | None, token: str | None) -> None:
        """Saves what is given, leaving the rest of the settings.

        Args:
            environment: ``sandbox`` or ``production``.
            communities: The communities.
            token: The Zenodo token.

        Example::

            config.save("sandbox", None, token)
        """
