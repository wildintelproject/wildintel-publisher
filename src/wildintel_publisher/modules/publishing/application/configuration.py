"""What each repository of a run is given: what it requires, and what is filled in for it."""
from __future__ import annotations

from pathlib import Path

from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareService
from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.products.domain.envelope import YOLO
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.domain.ports import PublishingConfig
from wildintel_publisher.modules.repositories.zenodo.domain.ports import ZenodoService
from wildintel_publisher.shared.errors import InvalidValue


class RepositoryConfiguration:
    """Completes the configuration of the repositories of a run before it starts."""

    def __init__(
        self, *, hfh: HFHService, zenodo: ZenodoService, b2share: B2ShareService, gbif: GBIFService,
        export: ProductExport, config: PublishingConfig,
    ) -> None:
        """Sets up the completion.

        Args:
            hfh: Hugging Face Hub.
            zenodo: Zenodo.
            b2share: B2SHARE.
            gbif: GBIF.
            export: The files of an export.
            config: The settings.
        """
        self._hfh, self._zenodo, self._b2share, self._gbif = hfh, zenodo, b2share, gbif
        self._export, self._config = export, config

    def complete(self, cfg: dict, *, version: str | None, timeout: int | None, dry_run: bool) -> dict:
        """One repository's configuration, ready to publish with.

        The saved token or credentials are used if none is given, and what is given is saved for the next time. A dry run
        asks for none of it, since it reaches no repository, and saves nothing.

        Args:
            cfg: What the user chose for the repository.
            version: The version of the run.
            timeout: Seconds to wait for one image.
            dry_run: Whether nothing is published.

        Returns:
            A new configuration.

        Raises:
            InvalidValue: a field this repository requires is missing.
            MissingCredentials: there is no token or password, given or saved.
        """
        repo = cfg["repo"]
        data = {**cfg, "version": version, "timeout": timeout}
        if dry_run:
            data["token"] = cfg.get("token") or "dry-run"
        elif repo == "hfh":
            if not cfg.get("repo_id"):
                raise InvalidValue("Missing the HuggingFace Hub repository (user_or_org/dataset).")
            data["token"] = self._hfh.resolve_token(cfg.get("token"))
            self._hfh.save_config(cfg["repo_id"], cfg.get("token"))
        elif repo == "zenodo":
            data["token"] = self._zenodo.resolve_token(cfg.get("token"), cfg.get("environment"))
            self._zenodo.save_config(cfg.get("environment"), cfg.get("communities"), cfg.get("token"))
        elif repo == "b2share":
            if not cfg.get("community_id"):
                raise InvalidValue("Missing the EUDAT B2SHARE community UUID.")
            data["token"] = self._b2share.resolve_token(cfg.get("token"), cfg.get("environment"))
            self._b2share.save_config(cfg.get("environment"), cfg["community_id"], cfg.get("token"))
        elif repo == "gbif":
            if not cfg.get("archive_url"):
                raise InvalidValue("Missing the archive URL where the Camtrap DP is already hosted.")
            if not cfg.get("publishing_organization_key") or not cfg.get("installation_key"):
                raise InvalidValue("Missing the GBIF publishing organization/installation UUID.")
            data["username"], data["password"] = self._gbif.resolve_credentials(
                cfg.get("username"), cfg.get("password"), cfg.get("environment"),
            )
            self._gbif.save_config(
                cfg.get("environment"), cfg["publishing_organization_key"], cfg["installation_key"],
                cfg.get("registry_language"), cfg.get("username"), cfg.get("password"),
            )
        if not data.get("output_dir"):
            data["output_dir"] = str(self._config.output_dir(repo))
        return data

    def drop_the_last_output(self, repos: list[dict], input_dir: Path) -> None:
        """A YOLO dataset publishes like a pipe: each repository hands the next what it needs and the last one hands
        nothing on, so it gets no output folder. Any other product keeps one per repository.

        Args:
            repos: The completed configurations, changed in place.
            input_dir: The product.
        """
        try:
            product_type = self._export.metadata(input_dir)["product_type"]
        except RuntimeError:
            return
        if product_type == YOLO and repos:
            repos[-1]["output_dir"] = None
