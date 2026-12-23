"""What a Camtrap DP's datapackage.json says of its license and its people."""
from __future__ import annotations

from typing import Optional

from wildintel_publisher.shared.errors import InvalidProduct

# Placeholder Trapper's own get_package_metadata() writes into a license
# scope ("data"/"media") when the classification project has no real license
# configured for it — see resolve_license/fix_datapackage_license.
PRIVATE_LICENSE_PLACEHOLDER = "private"


def resolve_license(licenses: list) -> dict:
    """The first real licence of a datapackage.json, the placeholders of Trapper left aside.

    There is no fallback: each source of a Camtrap DP patches it beforehand, so having none means the package must be fixed.

    Args:
        licenses: Its ``licenses``.

    Returns:
        ``id`` (short code), ``name`` (full title) and ``url``.

    Raises:
        InvalidProduct: there is no real licence.

    Examples:
        >>> resolve_license([{"name": "private"}, {"name": "CC-BY-4.0", "path": "https://x"}])
        {'id': 'CC-BY-4.0', 'name': 'CC-BY-4.0', 'url': 'https://x'}
    """
    for licence in licenses:
        if not isinstance(licence, dict):
            continue
        name = licence.get("name")
        if name and name != PRIVATE_LICENSE_PLACEHOLDER:
            return {"id": name, "name": licence.get("title") or name, "url": licence.get("path") or ""}

    raise InvalidProduct(
        f'datapackage.json has no real license (everything is "{PRIVATE_LICENSE_PLACEHOLDER}" '
        "placeholders, or the list is empty) — fill in title/description/license/authors by hand "
        "below, or set one explicitly at the source and regenerate the package."
    )


_CITATION_AUTHOR_ROLES = {"principalInvestigator", "contributor"}


def resolve_authors(contributors: list) -> list:
    """The authors of a Camtrap DP, from its contributors.

    Only those with role ``principalInvestigator``, ``contributor`` or none (the default of Camtrap DP): contacts, publisher and
    rights holders have their own places. There is no fallback to a generic author.

    Args:
        contributors: Its ``contributors``.

    Returns:
        ``name`` and ``affiliation`` of each; and the ``given_names`` and ``family_names`` of those whose contributor has both
        ``givenName`` and ``familyName`` (the names Data Package v2 gives a contributor): the title of a Camtrap DP contributor is one
        text, and it is not split by guessing, as a name such as "Ana María López Pérez" cannot be told apart.

    Raises:
        InvalidProduct: none is left with a name.

    Examples:
        >>> resolve_authors([{"title": "Ana", "organization": "UHU"}, {"title": "Bo", "role": "publisher"}])
        [{'name': 'Ana', 'affiliation': 'UHU'}]
        >>> resolve_authors([{"title": "A. M. López", "givenName": "Ana María", "familyName": "López Pérez"}])
        [{'name': 'Ana María López Pérez', 'affiliation': '', 'given_names': 'Ana María', 'family_names': 'López Pérez'}]
        >>> resolve_authors([{"title": "Ana Ruiz", "givenName": "Ana"}])
        [{'name': 'Ana Ruiz', 'affiliation': ''}]
    """
    authors = []
    for contributor in contributors:
        if not isinstance(contributor, dict):
            continue
        role = contributor.get("role") or "contributor"
        if role not in _CITATION_AUTHOR_ROLES:
            continue
        name = contributor.get("title")
        given = str(contributor.get("givenName") or "").strip()
        family = str(contributor.get("familyName") or "").strip()
        if given and family:
            authors.append({"name": f"{given} {family}", "affiliation": contributor.get("organization") or "", "given_names": given, "family_names": family})
            continue
        if not name:
            continue
        authors.append({"name": name, "affiliation": contributor.get("organization") or ""})

    if authors:
        return authors

    raise InvalidProduct(
        "datapackage.json has no 'contributor' with a name and a role of 'principalInvestigator' "
        "or 'contributor' — configure the administrators of the classification project in Trapper "
        "(get_contributors() derives them from there), or adjust contributor roles in the wizard."
    )


def resolve_contact(contributors: list) -> list:
    """The contributors with role ``contact``, for the ``contact`` of CITATION.cff; they are not authors too.

    Args:
        contributors: The contributors.

    Returns:
        ``name`` and ``affiliation`` of each; empty if none, as it is optional.
    """
    contacts = []
    for contributor in contributors:
        if not isinstance(contributor, dict) or contributor.get("role") != "contact":
            continue
        name = contributor.get("title")
        if not name:
            continue
        contacts.append({"name": name, "affiliation": contributor.get("organization") or ""})
    return contacts


def resolve_publisher(contributors: list) -> Optional[dict]:
    """The first contributor with role ``publisher``.

    CITATION.cff has no publisher at its root, only inside a reference, so it goes in ``preferred-citation``.

    Args:
        contributors: The contributors.

    Returns:
        ``name``, and ``website`` and ``email`` if said; None if there is none.

    Examples:
        >>> resolve_publisher([{"title": "UHU", "role": "publisher", "path": "https://uhu.es"}])
        {'name': 'UHU', 'website': 'https://uhu.es'}
    """
    for contributor in contributors:
        if not isinstance(contributor, dict) or contributor.get("role") != "publisher":
            continue
        name = contributor.get("title")
        if not name:
            continue
        publisher: dict = {"name": name}
        if contributor.get("path"):
            publisher["website"] = contributor["path"]
        if contributor.get("email"):
            publisher["email"] = contributor["email"]
        return publisher
    return None


def resolve_copyright_holders(contributors: list) -> list[str]:
    """The names of the contributors with role ``rightsHolder``.

    The copyright of CITATION.cff is one free text, put together with the year when that is known.

    Args:
        contributors: The contributors.

    Returns:
        The names; empty if none.
    """
    return [
        contributor["title"] for contributor in contributors
        if isinstance(contributor, dict) and contributor.get("role") == "rightsHolder" and contributor.get("title")
    ]
