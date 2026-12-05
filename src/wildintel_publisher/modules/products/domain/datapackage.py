"""The rules on the datapackage.json of a Camtrap DP, over its content in memory."""
from __future__ import annotations

from wildintel_publisher.modules.products.domain.contributors import PRIVATE_LICENSE_PLACEHOLDER

# A Camtrap DP needs a license for its data and one for its media.
LICENSE_SCOPES = ("data", "media")
# The version of the official schema validated against; 1.0.1 is the first that frictionless 5.17 can read.
CAMTRAP_DP_PROFILE_VERSION = "1.0.2"
CAMTRAP_DP_PROFILE_URL = (
    f"https://raw.githubusercontent.com/tdwg/camtrap-dp/{CAMTRAP_DP_PROFILE_VERSION}/camtrap-dp-profile.json"
)


def main_fields(data: dict) -> dict:
    """What publishing reads of a datapackage.json.

    Args:
        data: Its content.

    Returns:
        "name", "title", "description" and "version" if they say something; "licenses", "contributors", "homepage" and
        "temporal" always.
    """
    result = {key: data[key] for key in ("name", "title", "description", "version") if data.get(key)}
    result["licenses"] = data.get("licenses") or []
    result["contributors"] = data.get("contributors") or []
    result["homepage"] = data.get("homepage")
    result["temporal"] = data.get("temporal")
    return result


def merged(data: dict, updates: dict) -> dict:
    """A datapackage with some fields changed.

    Args:
        data: Its content.
        updates: The fields; a None changes nothing.

    Returns:
        A new content.

    Examples:
        >>> merged({"title": "a", "version": "1"}, {"title": "b", "version": None})
        {'title': 'b', 'version': '1'}
    """
    return {**data, **{key: value for key, value in updates.items() if value is not None}}


def add_missing_licenses(data: dict, *, license_id: str, license_name: str | None, license_url: str | None) -> list[str]:
    """Gives a license to each scope without a real one: none, or the placeholder Trapper writes when the project has
    none. The scopes that have one are not touched.

    Args:
        data: The content of datapackage.json, changed in place.
        license_id: The license to add.
        license_name: Its title.
        license_url: Its address.

    Returns:
        The scopes it was added to; empty if nothing changed.
    """
    licenses = data.get("licenses")
    if not isinstance(licenses, list):
        licenses = []
    real = {
        lic.get("scope") for lic in licenses
        if isinstance(lic, dict) and lic.get("name") and lic.get("name") != PRIVATE_LICENSE_PLACEHOLDER
    }
    missing = [scope for scope in LICENSE_SCOPES if scope not in real]
    if not missing:
        return []
    kept = [
        lic for lic in licenses
        if not (isinstance(lic, dict) and lic.get("name") == PRIVATE_LICENSE_PLACEHOLDER and lic.get("scope") in missing)
    ]
    data["licenses"] = kept + [
        {"name": license_id, "path": license_url, "title": license_name, "scope": scope} for scope in missing
    ]
    return missing


def clear_compression(data: dict, decompressed: set[str]) -> bool:
    """Removes the mark of compression of the tables that have been decompressed, so that no reader tries to again.

    Trapper writes in "path" the name already decompressed and marks it with "compression"; some exports write a "path"
    ending in ".gz" instead, which is renamed too.

    Args:
        data: The content of datapackage.json, changed in place.
        decompressed: The paths of the tables, as they are after decompressing.

    Returns:
        Whether anything changed.
    """
    resources = data.get("resources")
    if not isinstance(resources, list):
        return False
    changed = False
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        path = resource.get("path")
        if path in decompressed:
            if resource.pop("compression", None) is not None:
                changed = True
        elif isinstance(path, str) and path.endswith(".gz") and path[:-3] in decompressed:
            resource["path"] = path[:-3]
            resource.pop("compression", None)
            changed = True
    return changed
