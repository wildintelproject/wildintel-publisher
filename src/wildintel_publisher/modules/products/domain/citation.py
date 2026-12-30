"""How a dataset is cited, and the size bucket Hugging Face Hub gives it."""
from __future__ import annotations

import re


def format_copyright(copyright_holders: list[str] | None, year: str | int) -> str | None:
    """The copyright text, the same in CITATION.cff and in Zenodo.

    Args:
        copyright_holders: Who holds the rights.
        year: The year.

    Returns:
        ``© <year> <names>``, or None without holders.

    Examples:
        >>> format_copyright(["UHU", "IOP"], 2026), format_copyright([], 2026)
        ('© 2026 UHU, IOP', None)
    """
    return f"© {year} {', '.join(copyright_holders)}" if copyright_holders else None


def format_apa_author(author: dict) -> str:
    """An author of CITATION.cff in APA style.

    A person (``given_names``/``family_names``) is ``Family, I. I.``; an entity (only ``name``) is left as it is, as APA does with
    group authors.

    Args:
        author: The entry.

    Returns:
        The text.

    Examples:
        >>> format_apa_author({"given_names": "Ana Maria", "family_names": "Lopez"})
        'Lopez, A. M.'
    """
    if author.get("given_names"):
        initials = " ".join(f"{part[0]}." for part in author["given_names"].split() if part)
        return f"{author.get('family_names', '')}, {initials}".strip(", ")
    return author.get("name", "")


# What each product is called by the formats of citation: the ``type`` of CITATION.cff, which has dataset and software, and the
# description in brackets of APA 7. A model is cited as software, the way APA cites a computer program.
_CITATION_KINDS = {
    "software": ("software", "Computer software"),
    "ai_model": ("software", "Computer software"),
}


DEFAULT_CITATION_MESSAGE = "If you use this dataset, please cite it as below."

_CITATION_MESSAGES = {
    "software": "If you use this software, please cite it as below.",
    "ai_model": "If you use this model, please cite it as below.",
}


def citation_message(product_type: str | None, configured: str | None = None) -> str:
    """The sentence at the top of CITATION.cff, which says what is being cited.

    Args:
        product_type: The type of the product; None for any that is a collection of data.
        configured: A message the user has written in the settings; it is kept unless it is the default one, which says "dataset".

    Returns:
        The message.

    Examples:
        >>> citation_message("ai_model")
        'If you use this model, please cite it as below.'
        >>> citation_message("yolo")
        'If you use this dataset, please cite it as below.'
        >>> citation_message("ai_model", "Please cite this work.")
        'Please cite this work.'
    """
    if configured and configured != DEFAULT_CITATION_MESSAGE:
        return configured
    return _CITATION_MESSAGES.get(product_type or "", DEFAULT_CITATION_MESSAGE)


def citation_kind(product_type: str | None) -> tuple[str, str]:
    """How a product is cited.

    Args:
        product_type: The type of the product; None for any that is a collection of data.

    Returns:
        The ``type`` of CITATION.cff and the description APA puts in brackets.

    Examples:
        >>> citation_kind("software"), citation_kind("yolo"), citation_kind(None)
        (('software', 'Computer software'), ('dataset', 'Data set'), ('dataset', 'Data set'))
    """
    return _CITATION_KINDS.get(product_type or "", ("dataset", "Data set"))


def format_apa_citation(
    *, authors: list, title: str, version: str, date_released: str, publisher: str, url: str,
    copyright_holders: list[str] | None = None, product_type: str | None = None,
) -> str:
    """The citation of a dataset in APA (7th ed.), from the same data as CITATION.cff.

    The copyright goes after the address, which is found by its ``http(s)://`` and not by being last.

    Args:
        authors: The authors.
        title: Title.
        version: Version.
        date_released: ``YYYY-MM-DD``; ``n.d.`` if blank.
        publisher: Who publishes it; the caller says the fallback.
        url: Its address.
        copyright_holders: Who holds the rights.
        product_type: The type of the product, which says how it is described: a data set, computer software.

    Returns:
        The citation.

    Examples:
        >>> format_apa_citation(authors=[{"name": "A"}, {"name": "B"}], title="T", version="1.0",
        ...                     date_released="2026-01-02", publisher="P", url="https://x")
        'A & B (2026). *T* (Version 1.0) [Data set]. P. https://x'
    """
    author_strs = [format_apa_author(a) for a in authors]
    if len(author_strs) == 1:
        authors_part = author_strs[0]
    elif len(author_strs) == 2:
        authors_part = f"{author_strs[0]} & {author_strs[1]}"
    else:
        authors_part = ", ".join(author_strs[:-1]) + f", & {author_strs[-1]}"

    year = date_released.split("-")[0] if date_released else "n.d."

    citation = f"{authors_part} ({year}). *{title}* (Version {version}) [{citation_kind(product_type)[1]}]. {publisher}. {url}"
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
    """The ``size_categories`` label of a Dataset Card of Hugging Face.

    Args:
        example_count: How many examples are on disk.

    Returns:
        The label.

    Examples:
        >>> hf_size_category(999), hf_size_category(1000)
        ('n<1K', '1K<n<10K')
    """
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
    identifiers.append({"type": "doi" if kind == "doi" else "other", "value": value if kind == "doi" else url or value, "description": description})
    citation["identifiers"] = identifiers
    return citation


def with_readme_citation_url(text: str, url: str) -> str:
    """A README with `url` as the address of the quoted line of its "## Citation".

    The address is found by its "http(s)://", not as the last word: a copyright notice may follow it. It replaces whatever
    address is there (and the note of a sandbox DOI after it), so it can be done again with another DOI.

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
    # The note of a sandbox DOI that follows the address goes with it, so that doing it again does not repeat it.
    line = re.sub(r"https?://\S+(?: \(Zenodo Sandbox DOI, for testing only\))?", lambda _: url, match.group(0))
    return text[:heading + match.start()] + line + text[heading + match.end():]


def preferred_citation(
    *, title: str, authors: list, version: str, date_released: str, publisher: dict | None,
    copyright_holders: list[str] | None, product_type: str | None = None,
) -> dict | None:
    """The ``preferred-citation`` of a CITATION.cff, the only place of the format for a publisher or a copyright.

    Args:
        title: Title.
        authors: Authors.
        version: Version.
        date_released: Date.
        publisher: The publisher, or None.
        copyright_holders: Who holds the rights.
        product_type: The type of the product.

    Returns:
        It, or None when there is neither: repeating the rest would add nothing.
    """
    if not (publisher or copyright_holders):
        return None
    year = date_released.split("-")[0] if date_released else ""
    return {
        "type": citation_kind(product_type)[0], "title": title, "authors": authors, "version": version, "date_released": date_released,
        "publisher": publisher, "copyright": format_copyright(copyright_holders, year),
    }


def published_version(citation: object) -> str | None:
    """The version a published CITATION.cff says.

    Args:
        citation: Its content.

    Returns:
        It, or None; the placeholder of an old template is not one.

    Examples:
        >>> published_version({"version": 1.2}), published_version({"version": "REPLACE_WITH_VERSION"})
        ('1.2', None)
    """
    version = citation.get("version") if isinstance(citation, dict) else None
    if version is None or str(version).startswith("REPLACE_WITH"):
        return None
    return str(version)
