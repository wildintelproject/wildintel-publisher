"""What a dataset repository on Hugging Face Hub holds of an export."""
from __future__ import annotations

from wildintel_publisher.shared.errors import InvalidRequest

DEFAULT_VERSION = "1.0"
# HFH never makes a DOI of its own (Zenodo and B2SHARE do): it can only be given another's, cross-referenced.
PROVIDES_DOI = False

README_FILENAME = "README.md"
CITATION_FILENAME = "CITATION.cff"
CHECKSUM_FILENAME = "checksums-sha256.txt"
# The local record of an upload: repo_id and version, for whoever tags later without the build folder.
RECORD_FILENAME = "hfh_record.json"
# Written at prepare time, when the destination is not known yet; the upload replaces it.
PLACEHOLDER_REPO_ID = "REPLACE_WITH_HF_USER/dataset"

# Kept in the user's output folder beside the product's own files: syncing a DOI or PID later needs the three (it writes
# CITATION.cff and the README's citation, and hashes them again).
KEPT_EXTRA_FILES = [CITATION_FILENAME, CHECKSUM_FILENAME, README_FILENAME]
SYNC_FILENAMES = (CITATION_FILENAME, README_FILENAME, CHECKSUM_FILENAME)


def dataset_url(repo_id: str) -> str:
    return f"https://huggingface.co/datasets/{repo_id}"


def check_repo_id(repo_id: str) -> None:
    if "/" not in repo_id:
        raise InvalidRequest(f"Invalid repo_id: '{repo_id}' — must have the format user_or_organization/dataset.")


def with_new_hashes(checksum_lines: list[str], hashes: dict[str, str]) -> list[str]:
    """The lines of checksums-sha256.txt with those of the files in `hashes` replaced."""
    result = []
    for line in checksum_lines:
        parts = line.split(None, 1)
        result.append(f"{hashes[parts[1]]}  {parts[1]}" if len(parts) == 2 and parts[1] in hashes else line)
    return result
