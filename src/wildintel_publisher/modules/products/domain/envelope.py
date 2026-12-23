"""What every product shares: its types, the names of its files and the metadata it cannot do without."""
from __future__ import annotations

from typing import Literal

from wildintel_publisher.shared.errors import InvalidProduct

METADATA_FILENAME = "metadata.json"
# Where each public image of a Camtrap DP went when it was uploaded to a bucket (see modules/s3): published beside the package.
MEDIA_MANIFEST_FILENAME = "media_manifest.json"
CHECKSUM_FILENAME = "checksums-sha256.txt"
# Seconds to fetch one image.
DEFAULT_IMAGE_TIMEOUT = 60
# Decimals kept of the coordinates when they are anonymized.
DEFAULT_COORDINATE_DECIMALS = 2

CAMTRAPDP = "camtrapdp"
YOLO = "yolo"
SOFTWARE = "software"
AI_MODEL = "ai_model"
IMAGE_GALLERY = "image_gallery"
# The five of them, for what takes or says one.
ProductType = Literal["camtrapdp", "yolo", "software", "ai_model", "image_gallery"]

# Filenames every repo's prepare_*_export writes on top of a product's own
# files — a generic zip bundler (see zip_directory) excludes these so it
# only ever packs the product's actual data, regardless of product type.
# The folder of a repository that keeps folders for the generated documents of a record (the others leave them beside the README).
DOCUMENTATION_DIRNAME = "documentation"
GENERATED_FILENAMES = {
    "README.md", "LICENSE", "CITATION.cff", "checksums-sha256.txt", METADATA_FILENAME,
    # The documents of a YOLO record (see yolo_documentation): loose beside the README, never inside its zip.
    "methodology.md", "annotation_guidelines.md", "data_dictionary.md", "quality_report.md", "dataset_metadata.json",
    # The CodeMeta file of a software record (see software_manifest).
    "codemeta.json",
    # The same for an AI model (see ai_model_documentation).
    "model_card.md", "evaluation_report.md", "reproducibility.md", "inference.md", "model_metadata.json",
    # The same for an image gallery (see image_gallery_documentation); its methodology.md and data_dictionary.md are above.
    "image_catalog.csv", "gallery_metadata.json", "preview_contact_sheet.jpg",
    # The record of where each image of a Camtrap DP was hosted (see modules/s3).
    MEDIA_MANIFEST_FILENAME,
}

# A YOLO export built "in place" (see YoloAdapter.prepare) leaves this file in its build directory:
# it names the dataset directory the images and labels keep being read from.
SOURCE_POINTER_FILENAME = "yolo-source.json"

# Pipeline bookkeeping a build directory carries along but that is never part of a record: not
# uploaded, not listed in checksums-sha256.txt, not counted against a repository's limits.
# Names the files an export for Hugging Face added only for its viewer, which are not handed on to another repository.
HUB_VIEWER_FILENAME = "hfh-viewer-files.json"

BOOKKEEPING_FILENAMES = {METADATA_FILENAME, SOURCE_POINTER_FILENAME, HUB_VIEWER_FILENAME}

# What each repository writes in its build folder about its own record: never a file of the product.
RECORD_FILENAMES = {"hfh_record.json", "zenodo_record.json", "b2share_record.json"}

# Fields the extractor tries to fill from the product itself but that we
# genuinely need regardless — if any is still empty after extract_metadata,
# the UI should ask the user to fill it in before proceeding (see
# missing_required_fields). "homepage" is deliberately excluded: it's the
# one field allowed to stay null indefinitely (only set once a repo
# publishes in mirror mode — see write_homepage), never something to block on.
REQUIRED_METADATA_FIELDS = ("title", "description", "version", "license", "authors")


def require_release_tag(data: dict) -> None:
    """A software application is published only at a git tag of its version.

    The record is related to the repository at that tag, its documentation link is fixed to it and the code it archives is of that
    version: without one, what would be published is whatever the default branch holds that day. A snapshot of the code with no git
    history (a folder or a zip) has no tag: it is the version of its ``CITATION.cff``, and is published as it is.

    Args:
        data: The metadata of the product.

    Raises:
        InvalidProduct: it is a software application and no git tag matches its version.

    Examples:
        >>> require_release_tag({"product_type": "software", "version": "1.2.0", "release_tag": "v1.2.0"})
        >>> require_release_tag({"product_type": "yolo"})
        >>> require_release_tag({"product_type": "software", "version": "1.2.0", "source_snapshot": True})
        >>> require_release_tag({"product_type": "software", "version": "1.2.0"})
        Traceback (most recent call last):
        ...
        wildintel_publisher.shared.errors.InvalidProduct: The software has no git tag for version 1.2.0 (1.2.0 or v1.2.0 were looked for). Tag the release in the repository and read it again.
    """
    if data.get("product_type") != SOFTWARE or data.get("release_tag") or data.get("source_snapshot"):
        return
    version = data.get("version")
    looked = f"{version} or v{version}" if version else "none: it has no version"
    raise InvalidProduct(
        f"The software has no git tag for version {version or '(none)'} ({looked} were looked for). "
        "Tag the release in the repository and read it again."
    )


def missing_required_fields(data: dict) -> list[str]:
    """The required fields still empty, which the user has to fill in before publishing.

    Args:
        data: The metadata.

    Returns:
        Their names.

    Examples:
        >>> missing_required_fields({"title": "T", "description": "D", "version": "1", "license": {"id": "x"}, "authors": []})
        ['authors']
    """
    return [field for field in REQUIRED_METADATA_FIELDS if not data.get(field)]
