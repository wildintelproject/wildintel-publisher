"""The metadata of a product, before it is published."""
from __future__ import annotations

from pathlib import Path

from wildintel_publisher.modules.products.domain import camtrapdp_checks
from wildintel_publisher.modules.products.domain.camtrapdp_checks import Check
from wildintel_publisher.modules.products.domain.completeness import CHECKS, Finding, Level, check_completeness
from wildintel_publisher.modules.products.domain.homepage import hfh_repo_id_of
from wildintel_publisher.modules.products.domain.ports import Desktop, MediaProbe, ProductMetadataService, ProductStore

DATAPACKAGE_FIELDS = ("name", "title", "description", "version", "homepage", "contributors")


class MetadataUseCases(ProductMetadataService):
    """The metadata over a store of products and the desktop. See ``ProductMetadataService``."""

    def __init__(self, store: ProductStore, desktop: Desktop, probe: MediaProbe | None = None) -> None:
        """Puts the use cases together.

        Args:
            store: Products on disk.
            desktop: The desktop.
            probe: Asks addresses what they serve; without it the addresses are not asked for.
        """
        self._store, self._desktop, self._probe = store, desktop, probe

    def product_types(self) -> list[str]:
        """See ``ProductMetadataService.product_types``."""
        return self._store.product_types()

    def generate(
        self, product_type: str, input_dir: Path, *, anonymize_coordinates: bool = False, coordinate_decimals: int = 2,
        randomize_media_ids: bool = False, media_id_domain: str = "localhost", work_dir: Path | None = None,
    ) -> dict:
        """See ``ProductMetadataService.generate``."""
        return self._store.generate_metadata(
            product_type, input_dir, anonymize_coordinates=anonymize_coordinates, coordinate_decimals=coordinate_decimals,
            randomize_media_ids=randomize_media_ids, media_id_domain=media_id_domain, work_dir=work_dir,
        )

    def completeness(self, product_type: str, input_dir: Path) -> list[Finding]:
        """See ``ProductMetadataService.completeness``."""
        if product_type not in CHECKS:
            return []  # nothing to check: the product is not even read
        return check_completeness(product_type, self._store.completeness_data(product_type, input_dir))

    def source_checks(self, product_type: str) -> list[dict]:
        """See ``ProductMetadataService.source_checks``."""
        if product_type == "camtrapdp":
            return camtrapdp_checks.source_check_descriptions()
        return self._store.source_checks(product_type)

    def run_source_checks(self, product_type: str, input_dir: Path, checks: list[str]) -> list[dict]:
        """See ``ProductMetadataService.run_source_checks``."""
        if product_type == "camtrapdp":
            wanted = [c for c in checks if c in camtrapdp_checks.SOURCE_CHECKS]
            # What is asked of the network is asked only when one of its checks is: it is slow.
            asks = any(c in camtrapdp_checks.NETWORK_CHECKS for c in wanted)
            found = self.publication_checks(input_dir, public_urls="public_addresses" in wanted, check_urls=asks)
            return camtrapdp_checks.source_check_answers(found, wanted)
        return self._store.run_source_checks(product_type, input_dir, checks)

    def publication_checks(self, input_dir: Path, *, public_urls: bool = False, check_urls: bool = False, sample: int = 20) -> list[Check]:
        """See ``ProductMetadataService.publication_checks``."""
        tables = self._store.camtrapdp_tables(input_dir)
        found = camtrapdp_checks.check_package(
            tables["datapackage"], tables["deployments"], tables["media"], tables["observations"], public_urls=public_urls,
        )
        if check_urls and self._probe is not None:
            probe = self._probe
            answers: dict[str, tuple[int | None, str | None]] = {}

            def answer_of(address: str) -> tuple[int | None, str | None]:
                """What an address answers, asked once.

                Args:
                    address: The address.

                Returns:
                    Its status and ``Content-Type``.
                """
                if address not in answers:
                    answers[address] = probe.head(address)
                return answers[address]

            found += camtrapdp_checks.check_answers(camtrapdp_checks.sample_addresses(tables["media"], sample), answer_of)
        return sorted(found, key=lambda c: c.severity != "error")

    def read(self, input_dir: Path) -> dict:
        """See ``ProductMetadataService.read``."""
        return self._store.read_metadata(input_dir)

    def update(self, input_dir: Path, updates: dict) -> dict:
        """See ``ProductMetadataService.update``."""
        return self._store.update_metadata(input_dir, updates)

    def summary(self, input_dir: Path) -> dict:
        """See ``ProductMetadataService.summary``."""
        if not self._store.has_metadata(input_dir):
            raise FileNotFoundError(f"{input_dir / 'metadata.json'} not found.")
        data = self._store.read_metadata(input_dir)
        return {
            **{key: data.get(key) for key in ("product_type", "title", "description", "version", "license")},
            "authors": data.get("authors") or [], "homepage": data.get("homepage"),
            "hfh_repo_id": hfh_repo_id_of(data.get("homepage")),
        }

    def read_datapackage_fields(self, input_dir: Path) -> dict:
        # The contributors with every field they have, so that editing a role keeps the rest.
        """See ``ProductMetadataService.read_datapackage_fields``.

        The contributors keep every field they have, so that editing a role keeps the rest.
        """
        data = self._store.read_datapackage(input_dir)
        return {key: data.get(key) for key in DATAPACKAGE_FIELDS}

    def update_datapackage(self, input_dir: Path, updates: dict) -> None:
        """See ``ProductMetadataService.update_datapackage``."""
        self._store.update_datapackage(input_dir, updates)

    def datapackage_path(self, input_dir: Path) -> Path:
        """See ``ProductMetadataService.datapackage_path``."""
        return self._store.datapackage_path(input_dir)

    def open_folder(self, path: Path) -> None:
        """See ``ProductMetadataService.open_folder``."""
        self._desktop.open_folder(path)
