"""The contract of the GBIF registration, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from wildintel_publisher.shared.environment import Environment
from wildintel_publisher.shared.documents import Document


class GBIFService(ABC):
    """The contract of the module: registering a dataset hosted elsewhere, and writing its DOI back in Hugging Face Hub."""
    @abstractmethod
    def connection_defaults(self) -> Document:
        """The defaults of the settings; of the credentials, only whether they are there.

        Returns:
            ``environment``, ``publishing_organization_key``, ``installation_key``, ``keys_by_environment``, ``registry_language``, ``output_dir``, ``has_credentials`` and ``has_credentials_by_environment``.

        Example::

            gbif.connection_defaults()["environment"]
        """

    @abstractmethod
    def resolve_credentials(self, username: str | None, password: str | None, environment: str | None = None) -> tuple[str, str]:
        """The credentials to use: the given ones, else the environment variables, else the saved ones.

        Args:
            username: The user of gbif.org.
            password: Their password.
            environment: ``sandbox`` or ``production``.

        Returns:
            Username and password.

        Raises:
            MissingCredentials: One is missing.

        Example::

            username, password = gbif.resolve_credentials(None, None, "sandbox")
        """

    @abstractmethod
    def save_config(
        self, environment: Environment | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None:
        """Saves what is given, under the environment given or configured.

        Args:
            environment: ``sandbox`` or ``production``.
            publishing_organization_key: The organization.
            installation_key: The installation.
            registry_language: The language.
            username: The user of gbif.org.
            password: Their password.

        Example::

            gbif.save_config("sandbox", org_key, None, None, None, None)
        """

    @abstractmethod
    def test_credentials(self, username: str, password: str, environment: str) -> Document:
        """Tries a username and a password.

        Args:
            username: The user of gbif.org.
            password: Their password.
            environment: ``sandbox`` or ``production``.

        Returns:
            ``{"ok": True}``.

        Raises:
            BadCredentials: GBIF rejects them.
            RepositoryError: Any other answer.

        Example::

            gbif.test_credentials(username, password, "sandbox")
        """

    @abstractmethod
    def list_installations(self) -> list[Document]:
        """The installations of the settings.

        Returns:
            Them.

        Example::

            gbif.list_installations()
        """

    @abstractmethod
    def search_organization_datasets(self, organization_key: str, environment: str) -> list[Document]:
        """The datasets an organization has published; a public read.

        Args:
            organization_key: The organization.
            environment: ``sandbox`` or ``production``.

        Returns:
            ``key``, ``title`` and ``published`` for each.

        Raises:
            InvalidRequest: The environment is not one.
            RepositoryError: GBIF answers with an error.

        Example::

            gbif.search_organization_datasets(org_key, "sandbox")
        """

    @abstractmethod
    def validate_archive(self, url: str) -> Document:
        """Checks that an address holds what GBIF can crawl.

        Caught here, the failure would otherwise be GBIF's crawler giving up without saying anything.

        Args:
            url: A zip with a Camtrap DP.

        Returns:
            ``{"ok": True}``.

        Raises:
            InvalidRequest: It is not an http(s) address.
            SourceError: It cannot be downloaded.
            InvalidProduct: It is not a zip with a valid Camtrap DP whose media are all at public addresses.

        Example::

            gbif.validate_archive(url)
        """

    @abstractmethod
    def register(
        self, archive_url: str, output_dir: Path, *, environment: str, publishing_organization_key: Optional[str],
        installation_key: Optional[str], username: Optional[str], password: Optional[str], title: str, description: str,
        license_url: str, registry_language: str, homepage: Optional[str] = None, dataset_key: Optional[str] = None,
        dry_run: bool = False,
    ) -> Document:
        """Registers a dataset the first time, or updates it, and replaces its CAMTRAP_DP endpoint. No file is uploaded.

        The dataset updated is ``dataset_key`` if given; else the one the record in ``output_dir`` remembers; else a new one is created. The record is a single file: using ``output_dir`` for another dataset overwrites it, so giving ``dataset_key`` is the sure way.

        Args:
            archive_url: The public address of the package.
            output_dir: Where the record of the registration is kept.
            environment: ``sandbox`` or ``production``.
            publishing_organization_key: The organization.
            installation_key: The installation.
            username: The user of gbif.org.
            password: Their password.
            title: The title.
            description: The description.
            license_url: The address of the license.
            registry_language: The language.
            homepage: The page of the dataset.
            dataset_key: The dataset to update.
            dry_run: Only say what would be done.

        Returns:
            ``dataset_key``, ``environment``, ``archive_url``, ``dataset_page_url``, ``doi`` (only organizations with their own DataCite arrangement get one) and ``registered_at_utc``.

        Raises:
            InvalidRequest: The address or the environment is not valid.
            NotConfigured: Keys or credentials are missing.
            RepositoryError: A call to the Registry fails.

        Example::

            gbif.register(url, out, dry_run=True, **registration)
        """

    @abstractmethod
    def sync_doi(self, *, gbif_output_dir: Path, hfh_output_dir: Path, checksums_path: Optional[Path] = None) -> str:
        """Writes the DOI of the registered dataset in the export of Hugging Face Hub, locally. A GBIF DOI is always final.

        Args:
            gbif_output_dir: Where the record of the registration is.
            hfh_output_dir: The export.
            checksums_path: Where its checksums are, if elsewhere.

        Returns:
            The DOI.

        Raises:
            NotPrepared: The dataset has no DOI (the usual case: there is nothing to sync), or the export is not prepared.

        Example::

            doi = gbif.sync_doi(gbif_output_dir=out, hfh_output_dir=export)
        """

    @abstractmethod
    def publish_doi_to_hfh(
        self, *, gbif_output_dir: Path, hfh_output_dir: Path, hfh_repo_id: str, hfh_token: str,
        checksums_path: Path | None = None,
    ) -> Document:
        """``sync_doi``, and the upload of the changed files to the dataset on Hugging Face Hub.

        Args:
            gbif_output_dir: Where the record is.
            hfh_output_dir: The export.
            hfh_repo_id: The dataset there.
            hfh_token: Its token.
            checksums_path: The checksums; those of the export if None.

        Returns:
            ``doi`` and ``repo_url``.

        Raises:
            NotPrepared: As in ``sync_doi``.

        Example::

            gbif.publish_doi_to_hfh(gbif_output_dir=out, hfh_output_dir=export, hfh_repo_id="org/d", hfh_token=token)
        """


class GBIFRegistry(ABC):
    """GBIF's Registry API."""

    @abstractmethod
    def login_status(self, environment: str, username: str, password: str) -> int:
        """Asks the Registry who a user is.

        Args:
            environment: ``sandbox`` or ``production``.
            username: The user of gbif.org.
            password: Their password.

        Returns:
            The status of the answer; 200 if the credentials are good.

        Example::

            registry.login_status("sandbox", username, password)
        """

    @abstractmethod
    def published_datasets(self, environment: str, organization_key: str) -> list[Document]:
        """Every dataset an organization has published.

        Args:
            environment: ``sandbox`` or ``production``.
            organization_key: The organization.

        Returns:
            GBIF's Dataset objects.

        Raises:
            RepositoryError: GBIF answers with an error.

        Example::

            registry.published_datasets("sandbox", org_key)
        """

    @abstractmethod
    def create_dataset(self, environment: str, auth: tuple[str, str], payload: Document) -> str:
        """Registers a dataset.

        Args:
            environment: ``sandbox`` or ``production``.
            auth: Username and password.
            payload: The dataset.

        Returns:
            Its key.

        Raises:
            RepositoryError: GBIF answers with an error.

        Example::

            key = registry.create_dataset("sandbox", auth, payload)
        """

    @abstractmethod
    def update_dataset(self, environment: str, auth: tuple[str, str], key: str, payload: Document) -> None:
        """Updates a dataset.

        Args:
            environment: ``sandbox`` or ``production``.
            auth: Username and password.
            key: The key of the dataset.
            payload: The dataset.

        Raises:
            RepositoryError: GBIF answers with an error.

        Example::

            registry.update_dataset("sandbox", auth, key, payload)
        """

    @abstractmethod
    def replace_endpoint(self, environment: str, auth: tuple[str, str], key: str, endpoint_type: str, url: str) -> None:
        """Removes the endpoints of a type and adds one, so that no stale one is left.

        Args:
            environment: ``sandbox`` or ``production``.
            auth: Username and password.
            key: The key of the dataset.
            endpoint_type: The type.
            url: The address.

        Raises:
            RepositoryError: GBIF answers with an error.

        Example::

            registry.replace_endpoint("sandbox", auth, key, "CAMTRAP_DP", url)
        """

    @abstractmethod
    def dataset(self, environment: str, auth: tuple[str, str], key: str) -> Document:
        """A dataset.

        Args:
            environment: ``sandbox`` or ``production``.
            auth: Username and password.
            key: The key of the dataset.

        Returns:
            GBIF's Dataset object.

        Raises:
            RepositoryError: GBIF answers with an error.

        Example::

            registry.dataset("sandbox", auth, key).get("doi")
        """


class GBIFRecords(ABC):
    """The record of a registration."""
    @abstractmethod
    def read(self, output_dir: Path) -> Optional[Document]:
        """The record kept in a folder.

        Args:
            output_dir: The folder.

        Returns:
            It, or None.

        Example::

            records.read(out)
        """

    @abstractmethod
    def write(self, output_dir: Path, record: Document) -> None:
        """Keeps the record in a folder.

        Args:
            output_dir: The folder.
            record: The record.

        Example::

            records.write(out, record)
        """


class ArchiveInspector(ABC):
    """What looks inside the archive at an address."""
    @abstractmethod
    def media_paths(self, url: str) -> list[str]:
        """Downloads and validates the archive.

        Args:
            url: Its address.

        Returns:
            The filePath of its media.

        Raises:
            SourceError: It cannot be downloaded.
            InvalidProduct: It is not a zip, or not a valid Camtrap DP.

        Example::

            inspector.media_paths(url)
        """


class HubFiles(ABC):
    """The files of a dataset of Hugging Face Hub."""
    @abstractmethod
    def upload(self, *, repo_id: str, token: str, name: str, path: Path, message: str) -> None:
        """Uploads one file.

        Args:
            repo_id: The dataset.
            token: The token.
            name: Its name there.
            path: The file.
            message: The message of the commit.

        Example::

            hub.upload(repo_id="org/d", token=token, name="CITATION.cff", path=path, message="Add DOI")
        """


class GBIFConfig(ABC):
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
    def registry_language(self) -> str:
        """The language of what is registered.

        Returns:
            It.

        Example::

            config.registry_language()
        """

    @abstractmethod
    def output_dir(self) -> Path:
        """Where the records are kept.

        Returns:
            The folder.

        Example::

            config.output_dir()
        """

    @abstractmethod
    def value(self, field: str, environment: str | None = None) -> str | None:
        """A value saved for an environment.

        Args:
            field: ``publishing_organization_key``, ``installation_key``, ``username`` or ``password``.
            environment: The environment; the configured one if None.

        Returns:
            It, or None.

        Example::

            config.value("installation_key", "sandbox")
        """

    @abstractmethod
    def environment_credentials(self) -> tuple[str | None, str | None]:
        """The credentials of the environment variables.

        Returns:
            Username and password, each None if not set.

        Example::

            config.environment_credentials()
        """

    @abstractmethod
    def installations(self) -> list[Document]:
        """The saved installations.

        Returns:
            Them.

        Example::

            config.installations()
        """

    @abstractmethod
    def save(
        self, environment: Environment | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None:
        """Saves what is given, leaving the rest of the settings.

        Args:
            environment: ``sandbox`` or ``production``.
            publishing_organization_key: The organization.
            installation_key: The installation.
            registry_language: The language.
            username: The user of gbif.org.
            password: Their password.

        Example::

            config.save(None, None, None, None, username, password)
        """
