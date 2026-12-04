"""How a dataset is cited, and the size bucket Hugging Face Hub gives it."""
from __future__ import annotations

import re


def format_copyright(copyright_holders: list[str] | None, year: str | int) -> str | None:
    """"© <año> <nombre(s)>" — el texto libre de CFF's preferred-citation.copyright
    y del campo "copyright" de Zenodo (mismo texto en los dos sitios). None si
    no hay ningún titular."""
    return f"© {year} {', '.join(copyright_holders)}" if copyright_holders else None


def format_apa_author(author: dict) -> str:
    """Una entrada de autor de CITATION.cff en formato APA.

    Autores "person" (given_names/family_names) se formatean como
    "Apellidos, I. I."; autores "entity" (solo name, de los contributors de
    Trapper — nombre completo sin separar en nombre/apellidos) se dejan tal
    cual, como hace APA con autores de grupo/organización."""
    if author.get("given_names"):
        initials = " ".join(f"{part[0]}." for part in author["given_names"].split() if part)
        return f"{author.get('family_names', '')}, {initials}".strip(", ")
    return author.get("name", "")


def format_apa_citation(
    *, authors: list, title: str, version: str, date_released: str, publisher: str, url: str,
    copyright_holders: list[str] | None = None,
) -> str:
    """Cita en formato APA (7ª ed.) para un dataset, generada a partir de los
    mismos datos que CITATION.cff — mismo criterio que la tarjeta "Cite this
    repository" de GitHub. `publisher` es quien lo cita como editor (el
    contributor con role "publisher" — ver resolve_publisher —, no el
    nombre del repositorio de destino: cada caller resuelve ese fallback
    por su cuenta, ver hfh.py/zenodo.py/b2share.py's own write_readme).
    copyright_holders (los contributors con role "rightsHolder" — ver
    resolve_copyright_holders) se añade como un "© <año> <nombre(s)>" al
    final, después de la URL — patch_readme_citation_url localiza la URL
    por su propio patrón (http(s)://...), no por ser el último token de la
    línea, precisamente para que esto no la rompa."""
    author_strs = [format_apa_author(a) for a in authors]
    if len(author_strs) == 1:
        authors_part = author_strs[0]
    elif len(author_strs) == 2:
        authors_part = f"{author_strs[0]} & {author_strs[1]}"
    else:
        authors_part = ", ".join(author_strs[:-1]) + f", & {author_strs[-1]}"

    year = date_released.split("-")[0] if date_released else "n.d."

    citation = f"{authors_part} ({year}). *{title}* (Version {version}) [Data set]. {publisher}. {url}"
    if copyright_holders:
        citation += f" © {year} {', '.join(copyright_holders)}"
    return citation


# Hugging Face Hub's own `size_categories` Dataset Card bucket labels (see
# https://huggingface.co/docs/hub/en/datasets-cards#size-categories), keyed
# by the upper bound (exclusive) of the example count each one covers.
_HF_SIZE_CATEGORIES = [
    (1_000, "n<1K"),
    (10_000, "1K<n<10K"),
    (100_000, "10K<n<100K"),
    (1_000_000, "100K<n<1M"),
    (10_000_000, "1M<n<10M"),
    (100_000_000, "10M<n<100M"),
    (1_000_000_000, "100M<n<1B"),
    (10_000_000_000, "1B<n<10B"),
    (100_000_000_000, "10B<n<100B"),
    (1_000_000_000_000, "100B<n<1T"),
]


def hf_size_category(example_count: int) -> str:
    """The `size_categories` bucket label for a dataset with this many
    examples (images for YOLO, media items for Camtrap DP) — computed from
    what's actually on disk at prepare time, so it can't drift out of sync
    with the dataset the way a hand-maintained tag would."""
    for upper_bound, label in _HF_SIZE_CATEGORIES:
        if example_count < upper_bound:
            return label
    return "n>1T"


def with_identifier(
    citation: dict, *, value: str, kind: str, url: str | None, description: str, allow_as_primary: bool = True,
) -> dict:
    """A citation (the content of a CITATION.cff) with one more DOI or PID.

    A DOI becomes the main one ("doi" and "url") if that is allowed and there is none, or it already is it — so that
    confirming on release the DOI reserved on upload does not list it twice. Anything else goes to "identifiers", in the
    place of the one with the same description, so that those of several origins live together.

    Args:
        citation: The citation, changed in place.
        value: The identifier.
        kind: "doi", or another.
        url: Its address.
        description: What it is, which tells it apart from the others.
        allow_as_primary: Whether it may be the main one.

    Returns:
        The same citation.
    """
    already_primary = kind == "doi" and citation.get("doi") == value
    if kind == "doi" and allow_as_primary and (already_primary or not citation.get("doi")):
        citation["doi"] = value
        citation["url"] = url or citation.get("url")
        return citation
    identifiers = [
        item for item in (citation.get("identifiers") or [])
        if not (isinstance(item, dict) and item.get("description") == description)
    ]
    identifiers.append({"type": "doi" if kind == "doi" else "other", "value": url or value, "description": description})
    citation["identifiers"] = identifiers
    return citation


def with_readme_citation_url(text: str, url: str) -> str:
    """A README with `url` as the address of the quoted line of its "## Citation".

    The address is found by its "http(s)://", not as the last word: a copyright notice may follow it. It replaces whatever
    address is there, so it can be done again with another DOI.

    Args:
        text: The README.
        url: The new address.

    Returns:
        The new README; the same one if it has no such line.
    """
    heading = text.find("## Citation")
    if heading == -1:
        return text
    match = re.search(r"^> (?:.*\S)?$", text[heading:], flags=re.MULTILINE)
    if not match:
        return text
    line = re.sub(r"https?://\S+", url, match.group(0))
    return text[:heading + match.start()] + line + text[heading + match.end():]


def preferred_citation(
    *, title: str, authors: list, version: str, date_released: str, publisher: dict | None,
    copyright_holders: list[str] | None,
) -> dict | None:
    """The "preferred-citation" of a CITATION.cff, which is the only place of the format for a publisher or a copyright.

    Returns:
        It, or None when there is neither: repeating the rest would add nothing.
    """
    if not (publisher or copyright_holders):
        return None
    year = date_released.split("-")[0] if date_released else ""
    return {
        "type": "dataset", "title": title, "authors": authors, "version": version, "date_released": date_released,
        "publisher": publisher, "copyright": format_copyright(copyright_holders, year),
    }


def published_version(citation: object) -> str | None:
    """The version a published CITATION.cff says, or None. The placeholder of an old template is not one."""
    version = citation.get("version") if isinstance(citation, dict) else None
    if version is None or str(version).startswith("REPLACE_WITH"):
        return None
    return str(version)
