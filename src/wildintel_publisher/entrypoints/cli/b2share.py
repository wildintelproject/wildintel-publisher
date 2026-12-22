"""The commands of ``b2share`` (EUDAT).

``prepare`` has the same three ways with ``filePath`` of media.csv as that of Zenodo: ``--self-contained`` downloads the
images and puts them inside the zip, which is all that is uploaded, as a record of B2SHARE holds at most 100 files;
``--hfh-repo-id`` downloads nothing and points to Hugging Face Hub; neither leaves ``filePath`` as it is.

The commands only take the parameters; the work is ``B2ShareService``. Title, description, version, licence and authors come
from the product; what Camtrap DP has no place for (environment, community, token) comes from the settings.
"""
import logging
import os
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from wildintel_publisher.entrypoints.cli.hub_default import hub_repo_to_link
from wildintel_publisher.entrypoints.cli.services import service
from wildintel_publisher.entrypoints.cli.config_commands import build_section_config_app
from wildintel_publisher.entrypoints.config import (
    B2ShareSettings,
    get_b2share_output_dir,
    get_hfh_output_dir,
    get_trapper_output_dir,
    settings,
)
from wildintel_publisher.modules.repositories.b2share.domain.record import DEFAULT_MIN_IMAGE_EDGE, DEFAULT_VERSION
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_IMAGE_TIMEOUT
from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareService
from wildintel_publisher.shared.errors import MissingCredentials

console = Console()
app     = typer.Typer(help="Commands related to B2SHARE (EUDAT).")
app.add_typer(build_section_config_app("B2SHARE", B2ShareSettings), name="config")

B2SHARE_TOKEN_ENV_VAR = "B2SHARE_TOKEN"


def _require_token(environment: Optional[str] = None) -> str:
    """The token of B2SHARE: of ``B2SHARE_TOKEN``, else of the settings.

    Args:
        environment: ``sandbox`` or ``production``; that of the settings by default.

    Returns:
        The token.

    Raises:
        typer.Exit: there is none; it says how to get one.
    """
    try:
        return service(B2ShareService).resolve_token(None, environment)
    except MissingCredentials:
        pass  # said below, with how to get them
    base_url = "https://trng-b2share.eudat.eu" if (environment or settings.B2SHARE.environment) == "sandbox" else "https://b2share.eudat.eu"
    console.print(
        "[red]✘  No B2SHARE token configured.[/red]\n"
        f"   Get one at [bold]{base_url}/user/profile[/bold] (Applications -> Personal access tokens) "
        "and export it:\n"
        f"   [bold]export {B2SHARE_TOKEN_ENV_VAR}='...'[/bold]\n"
        "   or store it permanently: "
        "[bold]wildintel-publisher b2share config set sandbox_token[/bold] / [bold]production_token[/bold]"
    )
    raise typer.Exit(1)


def _require_community_id(community_id: Optional[str]) -> str:
    """The community, which is required.

    Args:
        community_id: The one given.

    Returns:
        It.

    Raises:
        typer.Exit: there is none.
    """
    if community_id:
        return community_id
    console.print(
        "[red]✘  Missing the EUDAT B2SHARE community UUID.[/red]\n"
        "   Request one at https://b2share.eudat.eu if you don't have one yet, and pass it with "
        "--community-id, or store it permanently: "
        "[bold]wildintel-publisher b2share config set sandbox_community_id=<uuid>[/bold] (or production_community_id)"
    )
    raise typer.Exit(1)


@app.command("prepare")
def prepare(
    input_dir: Optional[str] = typer.Option(
        None, "--input-dir",
        help=(
            "Directory with the already-downloaded Camtrap DP package (output of 'trapper "
            "download'). Defaults to $HOME/Documents/wildintel-publisher/trapper."
        ),
    ),
    output_dir: Optional[str] = typer.Option(
        None, "--output-dir",
        help=(
            "Directory where the B2SHARE record is prepared. "
            "Defaults to $HOME/Documents/wildintel-publisher/b2share."
        ),
    ),
    hfh_repo_id: Optional[str] = typer.Option(
        None, "--hfh-repo-id",
        help=(
            "HuggingFace Hub repository where the images live — linked from README.md, and (unless "
            "--self-contained) used to rewrite media.csv's filePath to the predictable HuggingFace "
            "Hub URL of each file. A Camtrap DP defaults to HFH.repo_id of the settings; any other product, to none."
        ),
    ),
    self_contained: Optional[bool] = typer.Option(
        None, "--self-contained/--no-self-contained",
        help=(
            "Same as 'zenodo prepare' --self-contained: downloads the public images and bundles "
            "datapackage.json/CSVs plus images/ into a single camtrapdp.zip (filePath relative to "
            "images/ inside it), removing the loose files afterwards. Needed because B2SHARE caps "
            "each record at 100 files — uploading one file per image would exceed that for most "
            "datasets. Takes precedence over --hfh-repo-id for the filePath rewrite. Defaults to "
            "enabled (mirror) for Camtrap DP when --hfh-repo-id isn't also given, disabled otherwise."
        ),
    ),
    version: str = typer.Option(
        DEFAULT_VERSION, "--version",
        help="Dataset version — written into README.md and CITATION.cff.",
    ),
    timeout: int = typer.Option(
        DEFAULT_IMAGE_TIMEOUT, "--timeout",
        help="Network timeout (seconds) to download each public image. Only applies with --self-contained.",
    ),
    overwrite: bool = typer.Option(
        False, "--overwrite",
        help="Allows reusing --output-dir even if it already exists and has content (overwriting it).",
    ),
    fit_archive_size: bool = typer.Option(
        True, "--fit-archive-size/--no-fit-archive-size",
        help=(
            "Camtrap DP + --self-contained only: before bundling, resize the already-downloaded "
            "images uniformly (never below --min-image-edge) if their combined size threatens to "
            "exceed --max-zip-file — camtrapdp.zip's final size is still checked against that limit "
            "either way, raising an error rather than letting the later upload to B2SHARE fail."
        ),
    ),
    max_zip_file: Optional[float] = typer.Option(
        None, "--max-zip-file",
        help="Camtrap DP + --self-contained only: camtrapdp.zip's own size budget, in GiB. Defaults to the per-file limit saved in the settings (B2SHARE.max_file_size_gb), else the record's own.",
    ),
    min_image_edge: int = typer.Option(
        DEFAULT_MIN_IMAGE_EDGE, "--min-image-edge",
        help="Camtrap DP + --self-contained only: never resize an image's longest edge below this many pixels, even if --max-zip-file is still exceeded.",
    ),
) -> None:
    """Prepares the B2SHARE record: copies the Camtrap DP from Trapper (public media only), and
    generates README.md, CITATION.cff, LICENSE and checksums-sha256.txt. Defaults to
    --self-contained (hosting the images on B2SHARE itself) for Camtrap DP, unless --hfh-repo-id
    is given (which points media.csv at HuggingFace Hub instead) — pass --no-self-contained to
    leave media.csv's filePath untouched instead."""
    resolved_input_dir = Path(input_dir) if input_dir else get_trapper_output_dir()
    resolved_output_dir = Path(output_dir) if output_dir else get_b2share_output_dir()
    try:
        service(B2ShareService).prepare(
            input_dir=resolved_input_dir,
            output_dir=resolved_output_dir,
            metadata=settings.B2SHARE,
            hfh_repo_id=hub_repo_to_link(hfh_repo_id, resolved_input_dir, settings.HFH.repo_id),
            self_contained=self_contained,
            version=version,
            image_timeout=timeout,
            overwrite=overwrite,
            fit_archive_size=fit_archive_size,
            max_zip_bytes=round(max_zip_file * 1024 ** 3) if max_zip_file else None,
            min_image_edge=min_image_edge,
        )
    except Exception as exc:
        logging.error("Could not prepare the B2SHARE record: %s", exc)
        raise typer.Exit(1) from exc


@app.command("upload")
def upload(
    output_dir: Optional[str] = typer.Option(
        None, "--output-dir",
        help=(
            "Directory of the already-prepared record (the same one from 'b2share prepare'). "
            "Defaults to $HOME/Documents/wildintel-publisher/b2share."
        ),
    ),
    environment: str = typer.Option(
        settings.B2SHARE.environment, "--environment",
        help="B2SHARE environment: 'sandbox' (testing) or 'production'. (B2SHARE.environment)",
    ),
    community_id: Optional[str] = typer.Option(
        None, "--community-id",
        help="UUID of the EUDAT B2SHARE community. Defaults to the one saved for the environment. (B2SHARE.sandbox_community_id/production_community_id)",
    ),
    hfh_repo_id: Optional[str] = typer.Option(
        None, "--hfh-repo-id",
        help="HuggingFace Hub repository to link (only relevant if the record was prepared without --self-contained).",
    ),
    existing_record_id: Optional[str] = typer.Option(
        None, "--existing-record-id",
        help=(
            "Id of an already-published B2SHARE record to create a proper linked NEW VERSION of "
            "(shares its parent id), instead of an unrelated fresh draft. Only consulted the first "
            "time (no b2share_record.json yet in --output-dir)."
        ),
    ),
) -> None:
    """Creates (or reuses) a B2SHARE draft and uploads the files of the already-prepared record (the
    single camtrapdp.zip in --self-contained mode, or the loose Camtrap DP files otherwise)."""
    resolved_output_dir = Path(output_dir) if output_dir else get_b2share_output_dir()
    token = _require_token(environment)
    community_id = _require_community_id(community_id or settings.B2SHARE.value_for("community_id", environment))

    try:
        service(B2ShareService).upload(
            resolved_output_dir, token=token, environment=environment, community_id=community_id,
            hfh_repo_id=hub_repo_to_link(hfh_repo_id, resolved_output_dir, settings.HFH.repo_id), existing_record_id=existing_record_id,
        )
    except Exception as exc:
        logging.error("Could not upload the record to B2SHARE: %s", exc)
        raise typer.Exit(1) from exc


@app.command("release")
def release(
    output_dir: Optional[str] = typer.Option(
        None, "--output-dir",
        help=(
            "Directory of the already-uploaded record (the same one from 'b2share upload'). "
            "Defaults to $HOME/Documents/wildintel-publisher/b2share."
        ),
    ),
) -> None:
    """Publishes (submits for publication) the B2SHARE draft. It may remain pending approval by
    a moderator of the EUDAT community — in that case, use 'b2share sync-pid' later."""
    resolved_output_dir = Path(output_dir) if output_dir else get_b2share_output_dir()
    # The token of the environment the record was UPLOADED to, not the settings' current one.
    try:
        environment = service(B2ShareService).record_environment(resolved_output_dir)
    except Exception as exc:
        logging.error("Could not publish the B2SHARE record: %s", exc)
        raise typer.Exit(1) from exc
    token = _require_token(environment)

    try:
        service(B2ShareService).release(resolved_output_dir, token=token)
    except Exception as exc:
        logging.error("Could not publish the B2SHARE record: %s", exc)
        raise typer.Exit(1) from exc


@app.command("sync-pid")
def sync_pid(
    b2share_output_dir: Optional[str] = typer.Option(
        None, "--b2share-output-dir",
        help=(
            "Directory of the already-published B2SHARE record (the same one from 'b2share release'). "
            "Defaults to $HOME/Documents/wildintel-publisher/b2share."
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
    """Reads the PID/DOI already assigned on B2SHARE (if any) and reflects it in the CITATION.cff of the
    HuggingFace Hub export (regenerating its checksums). The recommended next step is 'hfh upload'."""
    resolved_b2share_output_dir = Path(b2share_output_dir) if b2share_output_dir else get_b2share_output_dir()
    resolved_hfh_output_dir = Path(hfh_output_dir) if hfh_output_dir else get_hfh_output_dir()

    try:
        service(B2ShareService).sync_pid(
            b2share_output_dir=resolved_b2share_output_dir, hfh_output_dir=resolved_hfh_output_dir,
        )
    except Exception as exc:
        logging.error("Could not sync the PID/DOI with the HuggingFace Hub export: %s", exc)
        raise typer.Exit(1) from exc
