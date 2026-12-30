"""What a Camtrap DP must satisfy before it is published, over the rows of its tables in memory.

Unlike the schema, which ``frictionless`` checks, these are the things that make a publication fail later or be misleading: an
identifier repeated (the most usual cause of an ingestion refused by GBIF), a reference to what does not exist, images with no
license, addresses that are not public or are signed, and observations of a machine that do not say how sure it was.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import parse_qs, urlsplit

Row = dict[str, str]
Severity = Literal["error", "warning"]

# Query parameters of an address that expires or belongs to one person: never a public one.
SIGNED_PARAMETERS = {"rt", "access_token", "api_key", "apikey", "x-goog-signature", "x-goog-credential", "x-amz-security-token", "signature", "x-amz-signature", "x-amz-credential", "awsaccesskeyid", "expires", "x-amz-expires", "token", "sig", "se"}
MAX_EXAMPLES = 5


@dataclass(frozen=True)
class Check:
    """One thing found.

    Attributes:
        severity: ``error`` if the publication would fail or be wrong; ``warning`` if it is only worse.
        code: What it is, for a program to tell.
        message: Said to the user.
    """

    severity: Severity
    code: str
    message: str


# What the source step offers: one check for each thing a Camtrap DP can get wrong before it is published. Each has the codes of the
# findings that belong to it and the level it starts at: an error of ``check_package`` is *must*, a warning is *warn*, and what asks
# the network is *skip*, because it is slow and many packages have no address to ask for.
SOURCE_CHECKS: dict[str, tuple[str, str, tuple[str, str], str, tuple[str, ...]]] = {
    "identifiers_unique": (
        "No identifier is given twice", "GBIF refuses a dataset with a repeated deploymentID, mediaID or observationID",
        ("kind of identifier", "kinds of identifiers"), "must", ("duplicate-id",),
    ),
    "deployments_exist": (
        "Every deployment that is referred to exists", "media.csv and observations.csv name deployments that deployments.csv does not have",
        ("deployment", "deployments"), "must", ("unknown-deployment",),
    ),
    "media_exist": (
        "Every media that is referred to exists", "observations.csv names media that media.csv does not have",
        ("media", "media"), "must", ("unknown-media",),
    ),
    "media_license": (
        "The images have a license", "There are public images, but datapackage.json has no license with the scope media",
        ("license", "licenses"), "must", ("media-license",),
    ),
    "data_license": (
        "The data have a license", "datapackage.json has no license with the scope data",
        ("license", "licenses"), "warn", ("data-license",),
    ),
    "public_addresses": (
        "Public images have a public address", "GBIF keeps only an http(s) address as filePath, without a signature or a token that expires",
        ("kind of address", "kinds of addresses"), "warn", ("not-a-url", "signed-url"),
    ),
    "media_types": (
        "Public images say their type", "Without fileMediatype the type of file they are served as is not known",
        ("file", "files"), "warn", ("no-mediatype",),
    ),
    "machine_observations": (
        "Machine observations say how sure it was and which model", "classificationProbability and classifiedBy are missing",
        ("column", "columns"), "warn", ("machine-without-probability", "machine-without-model"),
    ),
    "addresses_answer": (
        "The addresses of the images answer", "Asks for a sample of them: each one must answer 200 with an image or a video",
        ("kind of problem", "kinds of problems"), "skip", ("unreachable", "http-status", "not-media"),
    ),
    "addresses_type": (
        "The addresses are served as their type says", "Asks for a sample of them: the type served must be the fileMediatype",
        ("kind of problem", "kinds of problems"), "skip", ("other-type",),
    ),
}
# What needs to ask the network.
NETWORK_CHECKS = ("addresses_answer", "addresses_type")


def source_check_descriptions() -> list[dict[str, Any]]:
    """The checks of the source step, as the web app lists them.

    Returns:
        Each with its ``id``, ``label``, ``description``, ``unit`` and ``default``.

    Examples:
        >>> offered = source_check_descriptions()
        >>> offered[0]["id"], offered[0]["default"], offered[-1]["default"]
        ('identifiers_unique', 'must', 'skip')
    """
    return [
        {"id": check, "label": label, "description": description, "unit": {"one": unit[0], "many": unit[1]}, "default": default}
        for check, (label, description, unit, default, _) in SOURCE_CHECKS.items()
    ]


def source_check_answers(found: list["Check"], checks: list[str]) -> list[dict[str, Any]]:
    """What each check found, from the findings of ``check_package`` and ``check_answers``.

    Args:
        found: Every finding.
        checks: The ids to answer; one that is not known is left out.

    Returns:
        One answer for each, as the checks of the other products give.

    Examples:
        >>> found = [Check("error", "duplicate-id", "2 mediaID(s) of media.csv are given to more than one row: a, b.")]
        >>> [(a["check"], a["ok"], a["total"]) for a in source_check_answers(found, ["identifiers_unique", "media_exist"])]
        [('identifiers_unique', False, 1), ('media_exist', True, 0)]
    """
    answers = []
    for check in checks:
        if check not in SOURCE_CHECKS:
            continue
        label, _, unit, _, codes = SOURCE_CHECKS[check]
        messages = [c.message for c in found if c.code in codes]
        answers.append({
            "check": check, "label": label, "ok": not messages, "total": len(messages), "failures": messages[:200], "truncated": len(messages) > 200,
            "message": "Passed." if not messages else f"{len(messages)} {unit[0] if len(messages) == 1 else unit[1]} fail it.",
            "failure_message": "What fails it, and where.",
        })
    return answers


def _examples(items: list[str]) -> str:
    """The first of them, for a message.

    Args:
        items: What was found.

    Returns:
        Them, joined, with an ellipsis if there are more.

    Examples:
        >>> _examples(["a", "b"]), _examples([str(i) for i in range(7)])
        ('a, b', '0, 1, 2, 3, 4 …')
    """
    return ", ".join(items[:MAX_EXAMPLES]) + (" …" if len(items) > MAX_EXAMPLES else "")


def _repeated(rows: list[Row], column: str) -> list[str]:
    """The values of a column that more than one row has.

    Args:
        rows: The table.
        column: The column.

    Returns:
        Them, in order of appearance.

    Examples:
        >>> _repeated([{"id": "a"}, {"id": "b"}, {"id": "a"}, {"id": ""}, {"id": ""}], "id")
        ['a']
    """
    seen: set[str] = set()
    twice: list[str] = []
    for row in rows:
        value = row.get(column, "").strip()
        if not value:
            continue
        if value in seen and value not in twice:
            twice.append(value)
        seen.add(value)
    return twice


def is_public(row: Row) -> bool:
    """Whether a media may be published.

    Args:
        row: A row of media.csv.

    Returns:
        True if ``filePublic`` says so.

    Examples:
        >>> is_public({"filePublic": "TRUE"}), is_public({"filePublic": "false"}), is_public({})
        (True, False, False)
    """
    return row.get("filePublic", "").strip().lower() in {"true", "1", "yes"}


def signed(address: str) -> bool:
    """Whether an address carries a signature, a token or a user, so that it expires or is of one person.

    Args:
        address: The address.

    Returns:
        True if its query has one, or it names a user or a password.

    Examples:
        >>> signed("https://x.org/a.jpg?X-Amz-Signature=abc&X-Amz-Expires=60"), signed("https://x.org/a.jpg?v=2"), signed("https://x.org/a.jpg")
        (True, False, False)
        >>> signed("https://user:secret@x.org/a.jpg")
        True
    """
    parts = urlsplit(address)
    if parts.scheme in ("http", "https") and "@" in parts.netloc:
        return True
    return any(key.lower() in SIGNED_PARAMETERS for key in parse_qs(parts.query))


def check_package(
    datapackage: dict, deployments: list[Row], media: list[Row], observations: list[Row], *, public_urls: bool = False,
) -> list[Check]:
    """Checks a package.

    Args:
        datapackage: Its ``datapackage.json``.
        deployments: The rows of ``deployments.csv``.
        media: The rows of ``media.csv``.
        observations: The rows of ``observations.csv``.
        public_urls: Whether the address of each public media must already be a public ``http(s)`` one: it must for GBIF, which keeps
            only that, and it is not yet before the images are hosted.

    Returns:
        What is wrong; none if all is well.

    Examples:
        >>> package = {"licenses": [{"name": "CC0-1.0", "scope": "data"}]}
        >>> deployments = [{"deploymentID": "d1"}, {"deploymentID": "d1"}]
        >>> media = [{"mediaID": "m1", "deploymentID": "d9", "filePublic": "true", "filePath": "images/a.jpg"}]
        >>> observations = [{"observationID": "o1", "mediaID": "m2", "classificationMethod": "machine"}]
        >>> [c.code for c in check_package(package, deployments, media, observations, public_urls=True)]  # doctest: +NORMALIZE_WHITESPACE
        ['duplicate-id', 'unknown-deployment', 'unknown-media', 'media-license', 'not-a-url', 'no-mediatype', 'machine-without-probability',
         'machine-without-model']
    """
    found: list[Check] = []

    def add(severity: Severity, code: str, message: str) -> None:
        found.append(Check(severity, code, message))

    for table, rows, column in (("deployments", deployments, "deploymentID"), ("media", media, "mediaID"), ("observations", observations, "observationID")):
        twice = _repeated(rows, column)
        if twice:
            add("error", "duplicate-id", f"{len(twice)} {column}(s) of {table}.csv are given to more than one row: {_examples(twice)}. GBIF refuses a dataset with repeated identifiers.")

    deployment_ids = {r.get("deploymentID", "") for r in deployments}
    unknown = sorted({r["deploymentID"] for r in media + observations if r.get("deploymentID") and r["deploymentID"] not in deployment_ids})
    if unknown:
        add("error", "unknown-deployment", f"{len(unknown)} deploymentID(s) are not in deployments.csv: {_examples(unknown)}.")
    media_ids = {r.get("mediaID", "") for r in media}
    missing = sorted({r["mediaID"] for r in observations if r.get("mediaID") and r["mediaID"] not in media_ids})
    if missing:
        add("error", "unknown-media", f"{len(missing)} mediaID(s) of observations.csv are not in media.csv: {_examples(missing)}.")

    public = [r for r in media if is_public(r)]
    scopes = {str(lic.get("scope", "")).lower() for lic in datapackage.get("licenses") or [] if isinstance(lic, dict)}
    if public and "media" not in scopes:
        add("error", "media-license", "There are public images but no license with scope \"media\" in datapackage.json: nobody is told what they may do with them.")
    if "data" not in scopes:
        add("warning", "data-license", "datapackage.json has no license with scope \"data\".")

    if public_urls:
        not_urls = [r.get("mediaID", "?") for r in public if not r.get("filePath", "").strip().lower().startswith(("http://", "https://"))]
        if not_urls:
            add("error", "not-a-url", f"{len(not_urls)} public media do not have an http(s) address as filePath (GBIF keeps only that): {_examples(not_urls)}.")
        signed_ids = [r.get("mediaID", "?") for r in public if signed(r.get("filePath", ""))]
        if signed_ids:
            add("error", "signed-url", f"{len(signed_ids)} public media have an address with a signature, a token or a user, which expires or is private: {_examples(signed_ids)}.")
    no_type = [r.get("mediaID", "?") for r in public if not r.get("fileMediatype", "").strip()]
    if no_type:
        add("warning", "no-mediatype", f"{len(no_type)} public media have no fileMediatype, so the type of file they are served as is not known: {_examples(no_type)}.")

    machine = [r for r in observations if r.get("classificationMethod", "").strip().lower() == "machine"]
    for column, code, what in (
        ("classificationProbability", "machine-without-probability", "how sure the machine was (classificationProbability)"),
        ("classifiedBy", "machine-without-model", "which model it was (classifiedBy)"),
    ):
        lacking = [r.get("observationID", "?") for r in machine if not r.get(column, "").strip()]
        if lacking:
            add("warning", code, f"{len(lacking)} observation(s) by a machine do not say {what}: {_examples(lacking)}.")
    return found


def sample_addresses(media: list[Row], size: int) -> list[tuple[str, str]]:
    """A few of the public addresses, spread over the table, to be asked for.

    Args:
        media: The rows of ``media.csv``.
        size: How many at most.

    Returns:
        Each address with the ``fileMediatype`` it should be served as (empty if not said).

    Examples:
        >>> rows = [{"filePublic": "true", "filePath": f"https://x.org/{i}.jpg", "fileMediatype": "image/jpeg"} for i in range(10)]
        >>> [a for a, _ in sample_addresses(rows, 3)]
        ['https://x.org/0.jpg', 'https://x.org/3.jpg', 'https://x.org/6.jpg']
        >>> sample_addresses([{"filePublic": "false", "filePath": "https://x.org/a.jpg"}], 3)
        []
    """
    addresses = [(r["filePath"].strip(), r.get("fileMediatype", "").strip()) for r in media
                 if is_public(r) and r.get("filePath", "").strip().lower().startswith(("http://", "https://"))]
    if size <= 0 or not addresses:
        return []
    if len(addresses) <= size:
        return addresses
    step = len(addresses) / size
    return [addresses[int(i * step)] for i in range(size)]


def check_answers(asked: list[tuple[str, str]], answer_of: Callable[[str], tuple[int | None, str | None]]) -> list[Check]:
    """Checks what the addresses answered.

    Args:
        asked: Each address and the ``fileMediatype`` it should be served as.
        answer_of: What an address answers: its status (None if it could not be reached) and its ``Content-Type``.

    Returns:
        What is wrong; none if every address gives the file.

    Examples:
        >>> answers = {"https://x.org/ok.jpg": (200, "image/jpeg"), "https://x.org/gone.jpg": (404, None), "https://x.org/page": (200, "text/html")}
        >>> [c.code for c in check_answers([(a, "image/jpeg") for a in answers], answers.__getitem__)]
        ['http-status', 'not-media']
    """
    problems: dict[str, list[str]] = {"unreachable": [], "http-status": [], "not-media": [], "other-type": []}
    for address, expected in asked:
        status, content_type = answer_of(address)
        kind = (content_type or "").split(";")[0].strip().lower()
        if status is None:
            problems["unreachable"].append(address)
        elif status != 200:
            problems["http-status"].append(f"{address} ({status})")
        elif not kind.startswith(("image/", "video/")):
            problems["not-media"].append(f"{address} ({kind or 'no type'})")
        elif expected and kind != expected.lower():
            problems["other-type"].append(f"{address} ({kind}, not {expected})")
    texts = {
        "unreachable": ("error", "could not be reached"),
        "http-status": ("error", "did not answer 200"),
        "not-media": ("error", "answered something that is not an image or a video, as a page of a web would"),
        "other-type": ("warning", "are served as another type than the fileMediatype says"),
    }
    return [
        Check(texts[code][0], code, f"{len(items)} of the addresses asked {texts[code][1]}: {_examples(items)}.")  # type: ignore[arg-type]
        for code, items in problems.items() if items
    ]
