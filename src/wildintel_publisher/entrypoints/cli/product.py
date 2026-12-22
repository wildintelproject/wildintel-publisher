"""The commands of ``product``: writing the metadata.json of a product already obtained, before publishing it.

``hfh prepare``, ``zenodo prepare`` and ``b2share prepare`` need this done on their ``--input-dir``.
"""
import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from wildintel_publisher.modules.products.domain.completeness import Level, summarize
from wildintel_publisher.entrypoints.cli.services import service
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_COORDINATE_DECIMALS, missing_required_fields
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService

console = Console()
app     = typer.Typer(help="Commands to prepare metadata.json for any supported product type.")


@app.command("generate-metadata")
def generate_metadata(
    input_dir: str = typer.Option(..., "--input-dir", help="Directory with the already-obtained product."),
    product_type: str = typer.Option(
        ..., "--product-type",
        help=f"One of: {', '.join(service(ProductMetadataService).product_types())}.",
    ),
    anonymize_coordinates: bool = typer.Option(
        False, "--anonymize-coordinates/--no-anonymize-coordinates",
        help=(
            "Rounds deployments.csv's latitude/longitude to --coordinate-decimals places, in "
            "--input-dir itself (Camtrap DP only) — a privacy option for sensitive camera-trap "
            "locations. Applied once here, so every repo that later prepares its own export from "
            "this same --input-dir (directly, or chained from another repo's own output) inherits "
            "the same already-anonymized coordinates automatically."
        ),
    ),
    coordinate_decimals: int = typer.Option(
        DEFAULT_COORDINATE_DECIMALS, "--coordinate-decimals",
        help="Decimal places to round to when --anonymize-coordinates is set (2 ≈ 1.1 km).",
    ),
    randomize_media_ids: bool = typer.Option(
        False, "--randomize-media-ids/--no-randomize-media-ids",
        help=(
            "Replaces every mediaID in media.csv (and matching observations.csv references) that "
            "isn't already a UUID with one derived from --media-id-domain, in --input-dir itself "
            "(Camtrap DP only) — keeps published mediaIDs from leaking the original export's own "
            "numbering convention, and collision-free against another source's own numbering "
            "(distinguished by --media-id-domain) if this data is later merged with another "
            "project's/repository's. Applied once here, same as --anonymize-coordinates."
        ),
    ),
    media_id_domain: str = typer.Option(
        "localhost", "--media-id-domain",
        help=(
            "Namespace used with --randomize-media-ids to derive each new mediaID — typically the "
            "domain of the Trapper server or public URL this product came from, so two different "
            "sources' own numbering never collides. Deterministic: the same --media-id-domain and "
            "original mediaID always produce the same UUID, so re-running this against the same "
            "source doesn't change ids that were already derived."
        ),
    ),
    work_dir: Optional[str] = typer.Option(
        None, "--work-dir",
        help=(
            "Camtrap DP: an EMPTY folder to make a copy of the package in and do everything there, so that --input-dir is never "
            "changed (the four tables are copied, the images are linked). metadata.json is written there, and every later command "
            "takes this folder as its --input-dir."
        ),
    ),
    in_place: bool = typer.Option(
        False, "--in-place",
        help=(
            "Camtrap DP: accept that --anonymize-coordinates and --randomize-media-ids rewrite the tables of --input-dir itself, with "
            "no copy of what they were. Without --work-dir, they are refused unless this is given."
        ),
    ),
) -> None:
    """Validates the product and writes metadata.json into --input-dir —
    required once, before 'hfh prepare'/'zenodo prepare'/'b2share prepare'
    can use --input-dir. With --work-dir, into that folder instead."""
    if product_type == "camtrapdp" and (anonymize_coordinates or randomize_media_ids) and work_dir is None and not in_place:
        logging.error(
            "--anonymize-coordinates and --randomize-media-ids rewrite the tables of --input-dir and cannot be undone. "
            "Use --work-dir <empty folder> to do it on a copy and keep the original as it is, or --in-place to rewrite it."
        )
        raise typer.Exit(1)
    try:
        metadata = service(ProductMetadataService).generate(
            product_type, Path(input_dir),
            anonymize_coordinates=anonymize_coordinates, coordinate_decimals=coordinate_decimals,
            randomize_media_ids=randomize_media_ids, media_id_domain=media_id_domain,
            work_dir=Path(work_dir) if work_dir else None,
        )
    except Exception as exc:
        logging.error("Could not generate metadata.json: %s", exc)
        raise typer.Exit(1) from exc

    written = work_dir if work_dir and product_type == "camtrapdp" else input_dir
    console.print(f"[green]✔  metadata.json written to {written} ({product_type}):[/green]")
    console.print(f"   title: {metadata.get('title')}")
    console.print(f"   license: {(metadata.get('license') or {}).get('id')}")
    authors = ", ".join(a.get("name") or "?" for a in metadata.get("authors") or [])
    console.print(f"   authors: {authors}")

    _print_completeness(product_type, Path(written))
    missing = missing_required_fields(metadata)
    if missing:
        console.print(
            f"[yellow]⚠  Missing required field(s): {', '.join(missing)} — "
            f"edit {written}/metadata.json before publishing.[/yellow]"
        )
    if written != input_dir:
        console.print(f"[dim]{input_dir} was not changed. From here on, use --input-dir {written}.[/dim]")


def _print_completeness(product_type: str, input_dir: Path) -> None:
    """Says how complete the description is at each level, and what the recommended level lacks.

    Args:
        product_type: The type of the product.
        input_dir: The product.
    """
    try:
        findings = service(ProductMetadataService).completeness(product_type, input_dir)
    except Exception as exc:  # the report is advice: it never stops the metadata from being written
        logging.warning("Could not check how complete the description is: %s", exc)
        return
    if not findings:
        return
    counts = summarize(findings)
    console.print("   completeness: " + ", ".join(f"{level.value} {met}/{total}" for level, (met, total) in counts.items()))
    for level in (Level.RECOMMENDED, Level.ADVANCED):
        lacking = [f.label for f in findings if f.level is level and not f.present]
        if lacking:
            console.print(f"   [dim]{level.value} still missing: {'; '.join(lacking)}[/dim]")


@app.command("completeness")
def completeness(
    input_dir: str = typer.Option(..., "--input-dir", help="Directory with the already-obtained product."),
    product_type: str = typer.Option(..., "--product-type", help="One of: software, ai_model, image_gallery."),
) -> None:
    """Says how complete the description of a product is at three levels (required, recommended and advanced)
    and what is missing. Only the required level has to be met to publish."""
    try:
        findings = service(ProductMetadataService).completeness(product_type, Path(input_dir))
    except Exception as exc:
        logging.error("Could not check the product: %s", exc)
        raise typer.Exit(1) from exc
    if not findings:
        console.print(f"There is nothing to check for a product of type {product_type}.")
        return
    for level in Level:
        rows = [f for f in findings if f.level is level]
        met = sum(f.present for f in rows)
        console.print(f"[bold]{level.value}[/bold] {met}/{len(rows)}")
        for finding in rows:
            console.print(f"  {'[green]✔[/green]' if finding.present else '[yellow]✘[/yellow]'} {finding.label}")
    if any(f.level is Level.REQUIRED and not f.present for f in findings):
        raise typer.Exit(1)


@app.command("publication-checks")
def publication_checks(
    input_dir: str = typer.Option(..., "--input-dir", help="Directory with the Camtrap DP."),
    public_urls: bool = typer.Option(False, "--public-urls", help="Every public media must already have a public http(s) address (for GBIF)."),
    check_urls: bool = typer.Option(False, "--check-urls", help="Ask for a sample of those addresses (goes to the network)."),
    sample: int = typer.Option(20, "--sample", help="How many addresses to ask for."),
) -> None:
    """Checks a Camtrap DP before it is published: repeated identifiers, references to what does not exist, a license for the
    images, addresses that are public and not signed, and machine observations that say how sure they were. It changes nothing.
    Exits with an error if something is wrong."""
    try:
        found = service(ProductMetadataService).publication_checks(Path(input_dir), public_urls=public_urls, check_urls=check_urls, sample=sample)
    except Exception as exc:
        logging.error("Could not check the package: %s", exc)
        raise typer.Exit(1) from exc
    if not found:
        console.print("[green]✔[/green] Nothing to fix.")
        return
    for check in found:
        console.print(f"{'[red]✘[/red]' if check.severity == 'error' else '[yellow]⚠[/yellow]'} {check.message}")
    if any(c.severity == "error" for c in found):
        raise typer.Exit(1)
