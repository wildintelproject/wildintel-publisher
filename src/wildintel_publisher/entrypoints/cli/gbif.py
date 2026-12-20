"""The commands of ``gbif``: registering (not uploading) in the Registry of GBIF a Camtrap DP already hosted elsewhere.

They only take the parameters; the work is ``GBIFService``. Title, description and licence come from metadata.json; what the
Registry asks and Camtrap DP has no place for (environment, keys of organisation and installation, credentials) comes from the
``GBIF`` section of the settings.
"""
import logging
import os
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from wildintel_publisher.entrypoints.cli.services import service
from wildintel_publisher.entrypoints.cli.config_commands import build_section_config_app
from wildintel_publisher.entrypoints.config import (
    GBIFSettings,
    get_gbif_output_dir,
    get_hfh_output_dir,
    get_trapper_output_dir,
    settings,
)
from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP
from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService
from wildintel_publisher.shared.errors import MissingCredentials

console = Console()
app     = typer.Typer(help="Commands related to GBIF (register a Camtrap DP already hosted elsewhere).")
app.add_typer(build_section_config_app("GBIF", GBIFSettings), name="config")

GBIF_USERNAME_ENV_VAR = "GBIF_USERNAME"
GBIF_PASSWORD_ENV_VAR = "GBIF_PASSWORD"


def _require_credentials(environment: Optional[str] = None) -> tuple:
    """The credentials of GBIF: of the environment variables, else of the settings.

    Args:
        environment: ``sandbox`` or ``production``; that of the settings by default.

    Returns:
        User and password.

    Raises:
        typer.Exit: they are missing; it says how to get them.
    """
    try:
        return service(GBIFService).resolve_credentials(None, None, environment)
    except MissingCredentials:
        pass  # said below, with how to get them
    console.print(
        "[red]✘  No GBIF Registry API credentials configured.[/red]\n"
        "   Sign up for a free account at [bold]https://www.gbif.org/user/profile[/bold] "
        "(or https://www.gbif-test.org for the sandbox — a separate account) and export it:\n"
        f"   [bold]export {GBIF_USERNAME_ENV_VAR}='...'[/bold]\n"
        f"   [bold]export {GBIF_PASSWORD_ENV_VAR}='...'[/bold]\n"
        "   or store them permanently: "
        "[bold]wildintel-publisher gbif config set sandbox_username[/bold] / "
        "[bold]sandbox_password[/bold] (or production_username / production_password)\n"
        "   Testing against --environment sandbox (gbif-test.org) only? GBIF publishes a "
        "shared demo login for exactly that — no signup needed: username "
        "[bold]ws_client_demo[/bold], password [bold]Demo123[/bold] (pairs with the demo "
        "organization/installation below)."
    )
    raise typer.Exit(1)


def _require_organization_and_installation(organization_key: Optional[str], installation_key: Optional[str]) -> tuple:
    """The publishing organisation and the installation, both required.

    Args:
        organization_key: The one given.
        installation_key: The one given.

    Returns:
        The two.

    Raises:
        typer.Exit: one is missing; it says how to get them.
    """
    if organization_key and installation_key:
        return organization_key, installation_key
    console.print(
        "[red]✘  Missing GBIF publishing organization/installation.[/red]\n"
        "   GBIF only accepts data from an [bold]organization[/bold] endorsed by a GBIF "
        "Participant Node — this is a manual review process (days, not instant) and cannot "
        "be automated via API:\n"
        "   1. Request endorsement at [bold]https://www.gbif.org/become-a-publisher[/bold] "
        "(see https://www.gbif.org/endorsement-guidelines for what the node looks at; "
        "sandbox equivalent requested separately via gbif-test.org).\n"
        "   2. Once endorsed, find your organization's UUID in its gbif.org page URL "
        "(https://www.gbif.org/publisher/<uuid>) and set it with:\n"
        "      [bold]wildintel-publisher gbif config set sandbox_publishing_organization_key=<uuid>[/bold] (or production_...)\n"
        "   3. From that same organization's admin page, add an installation (any technical "
        "type works, e.g. a plain IPT) and set its UUID (found the same way) with:\n"
        "      [bold]wildintel-publisher gbif config set sandbox_installation_key=<uuid>[/bold] (or production_...)\n"
        "   Just want to smoke-test --environment sandbox first, without registering "
        "anything of your own? GBIF's gbif-test.org demo login (username ws_client_demo / "
        "password Demo123) has permission to create datasets under a shared 'Test "
        "Organization #1' / 'Test HTTP installation' pair:\n"
        "      [bold]wildintel-publisher gbif config set sandbox_publishing_organization_key="
        "0a16da09-7719-40de-8d4f-56a15ed52fb6[/bold]\n"
        "      [bold]wildintel-publisher gbif config set sandbox_installation_key="
        "92d76df5-3de1-4c89-be03-7a17abad962a[/bold]\n"
        "   (shared/public — fine for a connectivity smoke test, not for anything you "
        "actually care about keeping)."
    )
    raise typer.Exit(1)


@app.command("register")
def register(
    archive_url: str = typer.Option(
        ..., "--archive-url",
        help=(
            "Public URL where the Camtrap DP package is already hosted (HuggingFace Hub, "
            "Zenodo, B2SHARE, your own server...) — GBIF will crawl it from there. No file "
            "is uploaded; this only registers that URL."
        ),
    ),
    input_dir: Optional[str] = typer.Option(
        None, "--input-dir",
        help=(
            "Directory carrying metadata.json (from 'product generate-metadata') — read for "
            "title/description/license. Defaults to $HOME/Documents/wildintel-publisher/trapper."
        ),
    ),
    output_dir: Optional[str] = typer.Option(
        None, "--output-dir",
        help=(
            "Directory where gbif_linked_dataset_record.json is read/written, to tell a first "
            "'register' (creates the dataset) from a later one (updates it). Defaults to "
            "$HOME/Documents/wildintel-publisher/gbif."
        ),
    ),
    environment: str = typer.Option(
        settings.GBIF.environment, "--environment",
        help="GBIF environment: 'sandbox' (gbif-test.org, testing) or 'production' (gbif.org). (GBIF.environment)",
    ),
    publishing_organization_key: Optional[str] = typer.Option(
        None, "--publishing-organization-key",
        help="UUID of your organization already registered on gbif.org. Defaults to the one saved for the environment. (GBIF.sandbox_publishing_organization_key/production_publishing_organization_key)",
    ),
    installation_key: Optional[str] = typer.Option(
        None, "--installation-key",
        help="UUID of your installation already registered on gbif.org. Defaults to the one saved for the environment. (GBIF.sandbox_installation_key/production_installation_key)",
    ),
    registry_language: str = typer.Option(
        settings.GBIF.registry_language, "--registry-language",
        help="Language code (ISO 639-2/T) required by the Registry API. (GBIF.registry_language)",
    ),
    dataset_key: Optional[str] = typer.Option(
        None, "--dataset-key",
        help=(
            "UUID of an existing GBIF dataset to update — takes priority over whatever "
            "--output-dir's own gbif_linked_dataset_record.json remembers. Omit to fall back "
            "to that file, or to create a brand new dataset if there's nothing there either."
        ),
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Shows what would be registered/updated, without calling the Registry API.",
    ),
) -> None:
    """Registers (or updates) the dataset in the GBIF Registry by API — no IPT involved.

    Requires that the Camtrap DP is already hosted somewhere public
    (--archive-url), and that GBIF.publishing_organization_key/
    installation_key are configured (create them once, by hand, on gbif.org
    or its sandbox gbif-test.org). Uses your gbif.org account credentials
    via the GBIF_USERNAME/GBIF_PASSWORD environment variables — the
    Registry API uses Basic Auth, not a token. The first run creates the
    dataset; later runs update its metadata and replace the CAMTRAP_DP
    endpoint with the current --archive-url.
    """
    resolved_input_dir = Path(input_dir) if input_dir else get_trapper_output_dir()
    resolved_output_dir = Path(output_dir) if output_dir else get_gbif_output_dir()

    username, password = _require_credentials(environment)
    organization_key, installation = _require_organization_and_installation(
        publishing_organization_key or settings.GBIF.value_for("publishing_organization_key", environment),
        installation_key or settings.GBIF.value_for("installation_key", environment),
    )

    try:
        metadata = service(ProductMetadataService).read(resolved_input_dir)
    except Exception as exc:
        logging.error("Could not read metadata.json: %s", exc)
        raise typer.Exit(1) from exc

    if metadata["product_type"] != CAMTRAPDP:
        console.print(
            f"[red]✘  GBIF only accepts Camtrap DP (biodiversity occurrence data) — "
            f"{resolved_input_dir} is a {metadata['product_type']!r} product.[/red]"
        )
        raise typer.Exit(1)

    license_info = metadata.get("license") or {}

    try:
        service(GBIFService).register(
            archive_url,
            resolved_output_dir,
            environment=environment,
            publishing_organization_key=organization_key,
            installation_key=installation,
            username=username,
            password=password,
            title=metadata["title"],
            description=metadata["description"],
            license_url=license_info.get("url") or "",
            registry_language=registry_language,
            homepage=metadata.get("homepage"),
            dataset_key=dataset_key,
            dry_run=dry_run,
        )
    except Exception as exc:
        logging.error("Could not register the dataset on GBIF: %s", exc)
        raise typer.Exit(1) from exc


@app.command("sync-doi")
def sync_doi(
    gbif_output_dir: Optional[str] = typer.Option(
        None, "--gbif-output-dir",
        help=(
            "Directory of the already-registered GBIF dataset (the same one from 'gbif register'). "
            "Defaults to $HOME/Documents/wildintel-publisher/gbif."
        ),
    ),
    hfh_output_dir: Optional[str] = typer.Option(
        None, "--hfh-output-dir",
        help=(
            "Directory of the already-prepared HuggingFace Hub export (the same one from 'hfh prepare'). "
            "Defaults to $HOME/Documents/wildintel-publisher/hfh."
        ),
    ),
) -> None:
    """Reads the DOI GBIF assigned to the dataset (if any — only organizations with their own
    DataCite arrangement configured with GBIF get one automatically) and reflects it in the
    CITATION.cff of the HuggingFace Hub export (regenerating its checksums). The recommended
    next step is 'hfh upload'."""
    resolved_gbif_output_dir = Path(gbif_output_dir) if gbif_output_dir else get_gbif_output_dir()
    resolved_hfh_output_dir = Path(hfh_output_dir) if hfh_output_dir else get_hfh_output_dir()

    try:
        service(GBIFService).sync_doi(
            gbif_output_dir=resolved_gbif_output_dir, hfh_output_dir=resolved_hfh_output_dir,
        )
    except Exception as exc:
        logging.error("Could not sync the DOI with the HuggingFace Hub export: %s", exc)
        raise typer.Exit(1) from exc
