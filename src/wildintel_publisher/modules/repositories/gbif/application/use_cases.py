"""Registering a Camtrap DP package already hosted elsewhere in GBIF's Registry."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from wildintel_publisher.modules.repositories.gbif.domain.ports import (
    ArchiveInspector,
    GBIFConfig,
    GBIFRecords,
    GBIFRegistry,
    GBIFService,
    HubFiles,
)
from wildintel_publisher.modules.repositories.gbif.domain.registry import (
    DATASET_PAGE_URL_TEMPLATES,
    ENDPOINT_TYPE,
    ENVIRONMENTS,
    REGISTRY_BASE_URLS,
    build_dataset_payload,
    RECORD_FILENAME,
    check_environment,
    check_media_paths_are_urls,
    dataset_summary,
    is_url,
)
from wildintel_publisher.modules.products.domain.ports import ExportCitation
from wildintel_publisher.shared.errors import BadCredentials, InvalidRequest, MissingCredentials, NotConfigured, NotPrepared, RepositoryError
from wildintel_publisher.shared.environment import Environment


class GBIFUseCases(GBIFService):
    """The use cases of the GBIF registration, over its ports: ``GBIFService``."""
    def __init__(
        self, config: GBIFConfig, registry: GBIFRegistry, records: GBIFRecords, archives: ArchiveInspector,
        citation: ExportCitation, hub: HubFiles, say: Callable[[str], None],
    ) -> None:
        """Builds the use cases.

        Args:
            config: The settings.
            registry: The Registry.
            records: The records of the registrations.
            archives: What looks inside an archive.
            citation: The citation of an export.
            hub: The files of Hugging Face Hub.
            say: Tells the person what is being done.
        """
        self._config, self._registry, self._records = config, registry, records
        self._archives, self._citation, self._hub, self._say = archives, citation, hub, say

    def _credentials_of(self, environment: str | None) -> tuple[str | None, str | None]:
        """The credentials there are for an environment, the environment variables first.

        Args:
            environment: ``sandbox`` or ``production``.

        Returns:
            Username and password, each None if missing.
        """
        username, password = self._config.environment_credentials()
        return username or self._config.value("username", environment), password or self._config.value("password", environment)

    def connection_defaults(self) -> dict:
        """See ``GBIFService.connection_defaults``."""
        def keys(environment: str | None = None) -> dict:
            """The keys saved for an environment.

            Args:
                environment: ``sandbox`` or ``production``.

            Returns:
                ``publishing_organization_key`` and ``installation_key``.
            """
            return {name: self._config.value(name, environment) for name in ("publishing_organization_key", "installation_key")}

        return {
            "environment": self._config.environment(),
            **keys(),
            # Per environment: the wizard's selector can differ from the saved default.
            "keys_by_environment": {env: keys(env) for env in ENVIRONMENTS},
            "registry_language": self._config.registry_language(),
            "output_dir": str(self._config.output_dir()),
            "has_credentials": all(self._credentials_of(None)),
            "has_credentials_by_environment": {env: all(self._credentials_of(env)) for env in ENVIRONMENTS},
        }

    def resolve_credentials(self, username: str | None, password: str | None, environment: str | None = None) -> tuple[str, str]:
        """See ``GBIFService.resolve_credentials``."""
        saved_username, saved_password = self._credentials_of(environment)
        username, password = username or saved_username, password or saved_password
        if not username or not password:
            raise MissingCredentials(
                "Missing GBIF Registry API credentials — provide a username/password, or save them "
                "in the configuration first."
            )
        return username, password

    def save_config(
        self, environment: Environment | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None:
        """See ``GBIFService.save_config``."""
        self._config.save(environment, publishing_organization_key, installation_key, registry_language, username, password)

    def test_credentials(self, username: str, password: str, environment: str) -> dict:
        """See ``GBIFService.test_credentials``."""
        status = self._registry.login_status(environment if environment in REGISTRY_BASE_URLS else "sandbox", username, password)
        if status in (401, 403):
            raise BadCredentials(f"Incorrect GBIF username/password (HTTP {status}).")
        if status != 200:
            raise RepositoryError(f"GBIF returned an unexpected error (HTTP {status}).")
        return {"ok": True}

    def list_installations(self) -> list[dict]:
        """See ``GBIFService.list_installations``."""
        return self._config.installations()

    def search_organization_datasets(self, organization_key: str, environment: str) -> list[dict]:
        """See ``GBIFService.search_organization_datasets``."""
        check_environment(environment)
        return [dataset_summary(d) for d in self._registry.published_datasets(environment, organization_key)]

    def validate_archive(self, url: str) -> dict:
        """See ``GBIFService.validate_archive``."""
        if not is_url(url):
            raise InvalidRequest(f"Archive URL must be a public http(s) URL, got: {url}")
        check_media_paths_are_urls(self._archives.media_paths(url))
        return {"ok": True}

    def register(
        self, archive_url: str, output_dir: Path, *, environment: str, publishing_organization_key: Optional[str],
        installation_key: Optional[str], username: Optional[str], password: Optional[str], title: str, description: str,
        license_url: str, registry_language: str, homepage: Optional[str] = None, dataset_key: Optional[str] = None,
        dry_run: bool = False,
    ) -> dict:
        """See ``GBIFService.register``."""
        if not is_url(archive_url):
            raise InvalidRequest(f"--archive-url must be a public http(s) URL, got: {archive_url}")
        check_environment(environment)
        if not publishing_organization_key or not installation_key:
            raise NotConfigured(
                "The GBIF publishing organization key and installation key of this environment must both be set — "
                "they can't be guessed. Register an organization/installation on gbif.org (or its "
                "sandbox at gbif-test.org) and set them with 'wildintel-publisher gbif config set "
                "<environment>_publishing_organization_key=...' / '<environment>_installation_key=...'."
            )
        if not username or not password:
            raise NotConfigured(
                "No GBIF Registry API credentials found. Set the GBIF_USERNAME/GBIF_PASSWORD "
                "environment variables, or store them with 'wildintel-publisher gbif config set "
                "<environment>_username' / '<environment>_password'."
            )

        auth = (username, password)
        if not dataset_key:
            previous = self._records.read(output_dir) or {}
            recorded = previous.get("environment", environment)
            if previous.get("dataset_key") and recorded != environment:
                raise InvalidRequest(
                    f"{RECORD_FILENAME} in this folder is of GBIF {recorded}, not of {environment}. Use another output folder, "
                    "or delete that file to register a new dataset."
                )
            dataset_key = previous.get("dataset_key")
        payload = build_dataset_payload(
            publishing_organization_key=publishing_organization_key, installation_key=installation_key,
            title=title, description=description, license_url=license_url,
            registry_language=registry_language, homepage=homepage,
        )

        if dry_run:
            self._say(
                f"[yellow]Dry run.[/yellow] Would {'update' if dataset_key else 'create'} the GBIF "
                f"dataset at {REGISTRY_BASE_URLS[environment]} with: {payload}"
            )
            self._say(f"[yellow]Dry run.[/yellow] Would then point its {ENDPOINT_TYPE} endpoint at: {archive_url}")
            return {
                "dataset_key": dataset_key, "environment": environment, "archive_url": archive_url,
                "dataset_page_url": None, "doi": None, "registered_at_utc": None,
            }

        if dataset_key:
            self._say(f"Updating existing GBIF dataset: {dataset_key}")
            self._registry.update_dataset(environment, auth, dataset_key, payload)
        else:
            self._say(f"Registering new GBIF dataset ({environment})...")
            dataset_key = self._registry.create_dataset(environment, auth, payload)
            self._say(f"Created GBIF dataset: {dataset_key}")

        self._say(f"Adding {ENDPOINT_TYPE} endpoint: {archive_url}")
        self._registry.replace_endpoint(environment, auth, dataset_key, ENDPOINT_TYPE, archive_url)
        # Some organizations have GBIF mint a DOI for every dataset of theirs; asked for apart, the answers above do not
        # reliably carry it.
        doi = self._registry.dataset(environment, auth, dataset_key).get("doi") or None

        page = DATASET_PAGE_URL_TEMPLATES[environment].format(key=dataset_key)
        record = {
            "dataset_key": dataset_key, "environment": environment, "archive_url": archive_url,
            "dataset_page_url": page, "doi": doi, "registered_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        self._records.write(output_dir, record)
        self._say(f"[green]✔  GBIF dataset registered: {page}[/green]")
        self._say("   GBIF crawls new/updated endpoints within a few hours — check back at the link above.")
        return record

    def sync_doi(self, *, gbif_output_dir: Path, hfh_output_dir: Path, checksums_path: Optional[Path] = None) -> str:
        """See ``GBIFService.sync_doi``."""
        doi = (self._records.read(gbif_output_dir) or {}).get("doi")
        if not doi:
            raise NotPrepared(
                f"The GBIF dataset in {gbif_output_dir} has no DOI — most organizations don't get one "
                "automatically (only those with their own DataCite arrangement configured with GBIF). "
                "There's nothing to sync."
            )
        if not self._citation.exists(hfh_output_dir):
            raise NotPrepared(f"{hfh_output_dir / 'CITATION.cff'} not found — run 'hfh prepare' first.")
        # The doi.org address, as for Zenodo's and B2SHARE's.
        self._citation.cite_doi(
            hfh_output_dir, doi=doi, url=f"https://doi.org/{doi}", description="GBIF DOI", checksums_path=checksums_path,
        )
        self._say(f"[green]✔  DOI {doi} reflected in {hfh_output_dir / 'CITATION.cff'}.[/green]")
        self._say("   Re-upload with [bold]hfh upload[/bold] to publish the change.")
        return doi

    def publish_doi_to_hfh(
        self, *, gbif_output_dir: Path, hfh_output_dir: Path, hfh_repo_id: str, hfh_token: str,
        checksums_path: Path | None = None,
    ) -> dict:
        """See ``GBIFService.publish_doi_to_hfh``."""
        checksums_path = checksums_path or (hfh_output_dir / "checksums-sha256.txt")
        doi = self.sync_doi(gbif_output_dir=gbif_output_dir, hfh_output_dir=hfh_output_dir, checksums_path=checksums_path)
        for name, path in self._citation.published_files(hfh_output_dir, checksums_path=checksums_path):
            self._hub.upload(
                repo_id=hfh_repo_id, token=hfh_token, name=name, path=path,
                message=f"Sync GBIF DOI ({doi}) via wildintel-publisher",
            )
        return {"doi": doi, "repo_url": f"https://huggingface.co/datasets/{hfh_repo_id}"}
