"""The rules on the tables of a Camtrap DP — media, observations, deployments — over their rows in memory.

A row is what `csv.DictReader` gives: each column of the header with its text. The functions that change rows change them
in place, and say what they changed, so that whoever reads and writes the files knows whether to write them.
"""
from __future__ import annotations

import hashlib
import uuid
from collections.abc import Callable

FILE_PUBLIC_COLUMN = "filePublic"
MEDIA_ID_COLUMN = "mediaID"
FILE_PATH_COLUMN = "filePath"
FILE_NAME_COLUMN = "fileName"
LATITUDE_COLUMN = "latitude"
LONGITUDE_COLUMN = "longitude"
OBSERVATION_LEVEL_COLUMN = "observationLevel"
TRUTHY_VALUES = {"true", "1", "yes"}

IMAGES_DIRNAME = "images"
# Hugging Face Hub refuses more than 10,000 files in one folder. The images are spread over subfolders named by 2 hex
# characters (256 of them, about 2.5 million images), taken from a hash of the file name: it can be worked out from
# media.csv alone and does not change from one run to another.
IMAGE_SHARD_HEX_CHARS = 2

Row = dict[str, str]


def image_bucket(file_name: str) -> str:
    """The subfolder of images/ a file goes in.

    Args:
        file_name: The name of the file.

    Returns:
        The first characters of the SHA-1 of the name.

    Examples:
        >>> image_bucket("IMG_0001.jpg") == image_bucket("IMG_0001.jpg"), len(image_bucket("IMG_0001.jpg"))
        (True, 2)
    """
    return hashlib.sha1(file_name.encode("utf-8")).hexdigest()[:IMAGE_SHARD_HEX_CHARS]


def public_media(rows: list[Row]) -> list[Row]:
    """The media that may be published: those whose ``filePublic`` says so.

    Args:
        rows: The media.

    Returns:
        Those rows.

    Examples:
        >>> public_media([{"filePublic": "TRUE"}, {"filePublic": "false"}, {}])
        [{'filePublic': 'TRUE'}]
    """
    return [row for row in rows if row.get(FILE_PUBLIC_COLUMN, "").strip().lower() in TRUTHY_VALUES]


def observations_of(rows: list[Row], media_ids: set) -> list[Row]:
    """The observations left once only `media_ids` remain.

    Args:
        rows: The observations.
        media_ids: The media that remain.

    Returns:
        Those of a remaining media, and those of no media at all (observations of an event).
    """
    return [row for row in rows if not row.get(MEDIA_ID_COLUMN) or row[MEDIA_ID_COLUMN] in media_ids]


def round_coordinates(rows: list[Row], decimals: int) -> int:
    """Blurs the coordinates of the deployments by rounding them: unlike a random shift, the same place always gives the
    same result, so every repository publishes the same one. Rows without a number are left as they are.

    Args:
        rows: The deployments, changed in place.
        decimals: How many decimals are kept; 2 is about 1 km.

    Returns:
        How many rows were rounded.
    """
    rounded = 0
    for row in rows:
        try:
            latitude, longitude = float(row[LATITUDE_COLUMN]), float(row[LONGITUDE_COLUMN])
        except (KeyError, TypeError, ValueError):
            continue
        row[LATITUDE_COLUMN] = str(round(latitude, decimals))
        row[LONGITUDE_COLUMN] = str(round(longitude, decimals))
        rounded += 1
    return rounded


def replace_media_ids(rows: list[Row], domain: str) -> dict[str, str]:
    """Replaces every media id that is not a UUID, so that the published ones do not tell how the source numbers them.

    The new id is derived from `domain` and the old one: two sources with the same numbers do not collide, and doing it
    again on the same source gives the same ids. One that already is a UUID is kept, so it can be done twice.

    Args:
        rows: The media, changed in place.
        domain: Where the ids come from, such as the domain of the Trapper server.

    Returns:
        {old id: new id} of those replaced.
    """
    replaced: dict[str, str] = {}
    for row in rows:
        old = row.get(MEDIA_ID_COLUMN)
        if not old:
            continue
        try:
            uuid.UUID(old)
            continue
        except ValueError:
            pass
        replaced[old] = row[MEDIA_ID_COLUMN] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{domain}:{old}"))
    return replaced


def apply_media_ids(rows: list[Row], replaced: dict[str, str]) -> int:
    """Updates the references to the media ids that ``replace_media_ids`` replaced.

    Args:
        rows: The rows, changed in place.
        replaced: The new id of each old one.

    Returns:
        How many rows changed.

    Examples:
        >>> rows = [{"mediaID": "1"}, {"mediaID": ""}]
        >>> apply_media_ids(rows, {"1": "x"}), rows[0]
        (1, {'mediaID': 'x'})
    """
    changed = 0
    for row in rows:
        old = row.get(MEDIA_ID_COLUMN)
        if old in replaced:
            row[MEDIA_ID_COLUMN] = replaced[old]
            changed += 1
    return changed


def hfh_media_url(repo_id: str, file_name: str, *, images_dirname: str = IMAGES_DIRNAME) -> str:
    """The address a file of images/ has on Hugging Face Hub.

    Args:
        repo_id: The dataset.
        file_name: The file.
        images_dirname: The folder of the images.

    Returns:
        The address.

    Examples:
        >>> hfh_media_url("me/lynx", "a.jpg").startswith("https://huggingface.co/datasets/me/lynx/resolve/main/images/")
        True
    """
    return (
        f"https://huggingface.co/datasets/{repo_id}/resolve/main/"
        f"{images_dirname}/{image_bucket(file_name)}/{file_name}"
    )


def point_media_to(rows: list[Row], address_of: Callable[[str], str | None]) -> tuple[int, list[str]]:
    """Sets the "filePath" of each media to its new address.

    Args:
        rows: The media, changed in place.
        address_of: The new address of a file name, or None to keep the one it has.

    Returns:
        How many rows changed, and the file names that kept theirs.
    """
    changed, kept = 0, []
    for row in rows:
        file_name = row.get(FILE_NAME_COLUMN)
        if not file_name:
            continue
        address = address_of(file_name)
        if address is None:
            kept.append(file_name)
            continue
        row[FILE_PATH_COLUMN] = address
        changed += 1
    return changed, kept


def observation_level(columns: list[str], rows: list[Row]) -> str | None:
    """The level of the observations.

    Args:
        columns: The columns of the table.
        rows: Its rows.

    Returns:
        ``"event"`` or ``"media"``, or None if they do not say one and only one.

    Examples:
        >>> observation_level(["observationLevel"], [{"observationLevel": "media"}])
        'media'
    """
    if OBSERVATION_LEVEL_COLUMN not in columns:
        return None
    levels = {row.get(OBSERVATION_LEVEL_COLUMN) for row in rows if row.get(OBSERVATION_LEVEL_COLUMN)}
    return levels.pop() if len(levels) == 1 else None
