"""The adapter of a Camtrap DP: its validation, metadata, filtering of private media, images and zip. See ``ProductAdapter``."""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path
from typing import Callable, Optional

from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.errors import InvalidProduct, SourceError
from wildintel_publisher.modules.products.domain.envelope import MEDIA_MANIFEST_FILENAME
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.modules.products.infrastructure.card_yaml import refuse_credentials
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import remove_gps_from_copies
from wildintel_publisher.modules.products.infrastructure import common, product

# Appended as the closing paragraph of every Camtrap DP's description (see
# extract_metadata below) — regardless of source (Trapper, a public URL, a
# local directory) or whether the user edited datapackage.json's own
# description by hand (e.g. the web wizard's metadata-editing step).
# Attribution wildintel-publisher itself always wants present in what ends
# up in metadata.json, and from there in every publish artifact that reads
# it (README.md, and the description actually sent to GBIF's Registry API —
# see GBIFService.register — Zenodo, B2SHARE).
CAMTRAPDP_DESCRIPTION_FOOTER = "Camtrap DP camera-trap dataset, published via the WildINTEL project. https://wildintel.eu/"


def _append_description_footer(description: Optional[str]) -> str:
    """A description with the attribution of WildINTEL at its end, which every Camtrap DP carries.

    Args:
        description: The description, or None.

    Returns:
        The same with the attribution once; only it for a blank one.

    Examples:
        >>> _append_description_footer(None) == CAMTRAPDP_DESCRIPTION_FOOTER
        True
        >>> _append_description_footer(_append_description_footer("Lynx.")).count(CAMTRAPDP_DESCRIPTION_FOOTER)
        1
    """
    description = (description or "").strip()
    if description.endswith(CAMTRAPDP_DESCRIPTION_FOOTER):
        return description  # already there — don't duplicate it
    if not description:
        return CAMTRAPDP_DESCRIPTION_FOOTER
    return f"{description}\n\n{CAMTRAPDP_DESCRIPTION_FOOTER}"


def _missing_images(failures: list[tuple[str, str]]) -> str:
    """What to say when some images could not be got.

    Args:
        failures: The (file name, reason) of each.

    Returns:
        How many, the first ones with their reason, and what to do.

    Examples:
        >>> print(_missing_images([("a.jpg", "not found"), ("b.jpg", "HTTP 404")]))
        2 image(s) could not be got, so nothing was published: a.jpg (not found); b.jpg (HTTP 404). Fix them and try again.
    """
    listed = "; ".join(f"{name} ({reason})" for name, reason in failures[:3])
    more = f"; and {len(failures) - 3} more" if len(failures) > 3 else ""
    return f"{len(failures)} image(s) could not be got, so nothing was published: {listed}{more}. Fix them and try again."



def _raw_datapackage(output_dir: Path) -> dict:
    """The datapackage.json as it is, or nothing if it cannot be read."""
    try:
        data = json.loads((output_dir / common.DATAPACKAGE_FILENAME).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}

class CamtrapDPAdapter(ProductAdapter):
    """``ProductAdapter`` of a Camtrap DP."""
    product_type = product.CAMTRAPDP
    always_mirror = False

    def __init__(self, download_workers: Callable[[], int]) -> None:
        # A setting, asked each time: it can change while the app runs.
        """Sets up the adapter.

        Args:
            download_workers: Gives how many images are got at once, as the settings say now.
        """
        self._download_workers = download_workers

    def validate(self, input_dir: Path) -> None:
        """See ``ProductAdapter.validate``."""
        common.validate_camtrap_dp(input_dir)

    def extract_metadata(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.extract_metadata``.

        It raises for nothing that is missing, which is left None or empty for the user to fill in. The description gets the attribution
        of WildINTEL.
        """
        datapackage_meta = common.read_datapackage_metadata(input_dir)
        try:
            license_info = common.resolve_license(datapackage_meta.get("licenses", []))
        except RuntimeError:
            license_info = None
        try:
            authors = common.resolve_authors(datapackage_meta.get("contributors", []))
        except RuntimeError:
            authors = []
        contact = common.resolve_contact(datapackage_meta.get("contributors", []))
        publisher = common.resolve_publisher(datapackage_meta.get("contributors", []))
        copyright_holders = common.resolve_copyright_holders(datapackage_meta.get("contributors", []))
        return {
            "title": datapackage_meta.get("title"),
            "description": _append_description_footer(datapackage_meta.get("description")),
            "version": datapackage_meta.get("version"),
            "license": license_info,
            "authors": authors,
            "contact": contact,
            "publisher": publisher,
            "copyright_holders": copyright_holders,
            "collection_period": product.resolve_collection_period(datapackage_meta.get("temporal")),
            "homepage": datapackage_meta.get("homepage"),
        }

    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """See ``ProductAdapter.checkout_release``."""
        return None  # Camtrap DP's raw source isn't a git checkout in this pipeline's sense

    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> None:
        """See ``ProductAdapter.prepare``.

        The published datapackage.json gets the same attribution as the metadata; the input is not touched. Private media and their
        observations are removed.

        Raises:
            SourceError: with ``mirror``, some public image could not be got.
        """
        refuse_credentials(input_dir / common.DATAPACKAGE_FILENAME)
        common.copy_core_camtrapdp_files(input_dir, output_dir)
        # The record of where the images were hosted, if they were: it goes out with the package, so that whoever reads it knows
        # which file each address is.
        if (input_dir / MEDIA_MANIFEST_FILENAME).is_file():
            shutil.copy2(input_dir / MEDIA_MANIFEST_FILENAME, output_dir / MEDIA_MANIFEST_FILENAME)

        # The PUBLISHED datapackage.json itself must carry the same
        # attribution its description gets in metadata.json (see
        # extract_metadata) — copy_core_camtrapdp_files above only copies
        # input_dir's own datapackage.json byte-for-byte, so without this it
        # would ship without the footer even though metadata.json (and
        # everything generated from it — README.md, GBIF's registered
        # description, Zenodo/B2SHARE) already has it. Patched only on the
        # OUTPUT copy — input_dir (the working copy, or the user's own
        # original) is never touched.
        output_datapackage_meta = common.read_datapackage_metadata(output_dir)
        common.update_datapackage_fields(output_dir, {
            "description": _append_description_footer(output_datapackage_meta.get("description")),
        })

        self.validate(output_dir)

        public_media_ids = common.keep_only_public_media(output_dir)
        common.drop_observations_of_removed_media(output_dir, public_media_ids)
        if mirror:
            common.make_file_names_distinct(output_dir)
            failures = common.download_public_images(
                output_dir, input_dir=media_dir or input_dir, timeout=image_timeout, cache_dir=media_cache_dir,
                workers=self._download_workers(),
            )["failures"]
            # A package that says it holds the images and does not is not published.
            if failures:
                raise SourceError(_missing_images(failures))
            if common.coordinates_are_anonymised(output_dir):
                remove_gps_from_copies(output_dir)

    def working_copy(self, input_dir: Path, work_dir: Path) -> Path:
        """See ``ProductAdapter.working_copy``."""
        return common.make_working_copy(input_dir, work_dir)

    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """See ``ProductAdapter.anonymize_coordinates``."""
        common.anonymize_deployment_coordinates(input_dir, decimals=decimals)

    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """See ``ProductAdapter.randomize_media_ids``."""
        common.randomize_media_ids(input_dir, domain=domain)

    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """See ``ProductAdapter.extract_core_files``.

        From a self-contained export they are taken out of its zip, without the root folder it nests them in.
        """
        target_dir.mkdir(parents=True, exist_ok=True)
        if (output_dir / common.DATAPACKAGE_FILENAME).is_file():
            for filename in common.CORE_CAMTRAPDP_FILES:
                source = output_dir / filename
                if source.is_file():
                    shutil.copy2(source, target_dir / filename)
            return

        # --self-contained mode already bundled datapackage.json/deployments.csv/
        # media.csv/observations.csv (and images/, if embedded) into a zip and
        # removed the loose copies (see common.write_local_zip/
        # cleanup_self_contained_sources) — pull them back out of that zip
        # instead, so this repo's own "prepared" output (output_mode='prepared')
        # and whatever repo comes next in the publish order (see
        # PublishingService's chaining) still get something usable.
        zip_path = next(output_dir.glob("*.zip"), None)
        if zip_path is None:
            return
        with zipfile.ZipFile(zip_path) as zf:
            names = [name for name in zf.namelist() if not name.endswith("/")]
            # write_local_zip(embed_images=True) nests everything under a
            # single root folder (the zip's own stem) so the same archive
            # also works as GBIF's --archive-url — strip that one common
            # prefix back off here so target_dir ends up flat again, same as
            # every other branch of this method.
            root_prefix = ""
            if names:
                first_root = names[0].split("/", 1)[0] + "/"
                if all(name.startswith(first_root) for name in names):
                    root_prefix = first_root
            for name in names:
                destination = member_path(target_dir, name[len(root_prefix):])
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(zf.read(name))

    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """See ``ProductAdapter.link_media_to_hfh``."""
        return common.rewrite_media_filepaths_to_hfh(output_dir, hfh_repo_id)

    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """See ``ProductAdapter.bundle_local_zip``."""
        common.write_local_zip(output_dir, zip_filename=zip_path.name, embed_images=embed_images)

    def readme_context(self, output_dir: Path) -> dict:
        # Hugging Face Hub Dataset Card discovery fields (see
        # README-camtrapdp-body.md.j2's frontmatter) — size_category is
        # computed from media.csv's own row count (public media only, since
        # this runs after prepare's keep_only_public_media), never
        # hand-maintained, so it can't go stale.
        """See ``ProductAdapter.readme_context``."""
        _, media_rows = common.read_csv(output_dir / common.MEDIA_CSV_FILENAME)
        datapackage = _raw_datapackage(output_dir)
        licenses = [item for item in datapackage.get("licenses") or [] if isinstance(item, dict) and item.get("name")]
        try:
            main_license = common.resolve_license(licenses)["id"]
        except InvalidProduct:
            main_license = None
        return {
            "task_categories": ["image-classification"],
            "tags": ["wildlife", "camera-trap", "camtrap-dp"],
            "size_category": common.hf_size_category(len(media_rows)),
            "sources": [
                {"title": item.get("title"), "path": item.get("path")} for item in datapackage.get("sources") or []
                if isinstance(item, dict) and (item.get("title") or item.get("path"))
            ],
            # The licenses of datapackage.json other than the one the README and the citation name: the media often have their own.
            "other_licenses": [
                {"name": item["name"], "scope": item.get("scope")} for item in licenses if item["name"] != main_license
            ],
        }
