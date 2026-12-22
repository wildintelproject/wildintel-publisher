"""The rules of the flow that publishes a new version of a record: its steps, what stops it and what it publishes with.

The state of a flow is a plain dict: ``flow_id``, ``record_id``, ``product_type``, ``title``, ``path``, ``version``,
``asked_version``, ``previous_version``, ``resolved`` (what the user chose for each conflict), ``running``, ``ready``,
``input_dir``, ``steps`` (by name: ``status``, ``message`` and what the step has to show), ``targets``, ``needs_token``
and ``comparison``."""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from wildintel_publisher.modules.products.domain.versions import highest_version

STEPS = ("source", "checks", "previous", "metadata", "destinations")
PENDING, RUNNING, OK, WARNING, WAITING, FAILED = "pending", "running", "ok", "warning", "waiting", "failed"
# The keys of data.yaml a flow writes back; the version goes apart.
DATA_YAML_KEYS = (
    "title", "description", "homepage", "funding", "acknowledgements", "license", "authors", "publisher", "copyright_holders",
    "acquisition", "annotation", "inclusion_criteria", "preprocessing", "limitations", "usage", "related_publications", "contact", "language", "grants",
)
# Those that can be read again with nothing to ask: a folder, a zip file and a zip at an address.
REPEATABLE_SOURCES = ("local", "zip", "archive")
# As the assistant proposes them, for records that did not keep theirs.
DEFAULT_CHECKS = {
    "image_labels": "warn", "orphan_labels": "warn", "class_use": "warn", "class_ids": "must",
    "split_leakage": "warn", "repeated_images": "warn", "near_duplicates": "skip", "gps_images": "must",
}
# What a configuration has when the recipe does not say.
REPO_DEFAULTS = {"mirror_images": True, "output_mode": "prepared", "private": True}
IMAGE_TIMEOUT = 60
_LOOKUP_ORDER = ("zenodo", "b2share", "hfh", "gbif")


def why_it_cannot_repeat(record: dict) -> Optional[str]:
    """Whether a record has what a flow needs.

    Args:
        record: The record.

    Returns:
        Why it cannot be repeated, or None.

    Examples:
        >>> why_it_cannot_repeat({"product_type": "camtrapdp"})
        'Only AI datasets (YOLO) can be repeated for now: publish a new version with the assistant.'
    """
    if record.get("product_type") != "yolo":
        return "Only AI datasets (YOLO) can be repeated for now: publish a new version with the assistant."
    if (record.get("source") or {}).get("kind") not in REPEATABLE_SOURCES:
        return "Where this was read from is not known: publish a new version with the assistant."
    if not (record.get("recipe") or {}).get("repos"):
        return "How this was published is not known: publish a new version once with the assistant."
    return None


def source_text(record: dict) -> str:
    """What a record was read from, as the user would type it.

    Args:
        record: The record.

    Returns:
        The path or the address.

    Examples:
        >>> source_text({"source": {"kind": "archive", "params": {"url": "https://example.org/a.zip"}}})
        'https://example.org/a.zip'
    """
    params = (record.get("source") or {}).get("params") or {}
    return str(params.get("path") or params.get("url") or "")


def new_state(flow_id: str, record: dict, *, path: Optional[str], version: Optional[str], resolved: dict[str, str]) -> dict:
    """A flow about to start.

    Args:
        flow_id: Its id, which is also its session.
        record: What it repeats.
        path: The folder, zip or address to read, if not the recorded one.
        version: The version asked for, if any.
        resolved: ``mine`` or ``source`` by field in conflict.

    Returns:
        The state, with every step pending.
    """
    return {
        "flow_id": flow_id, "record_id": record["id"], "product_type": record["product_type"], "title": record["title"],
        "path": path or source_text(record), "version": None, "asked_version": version,
        "previous_version": None, "resolved": dict(resolved), "running": True, "ready": False, "input_dir": None,
        "steps": {name: {"status": PENDING, "message": ""} for name in STEPS},
        "targets": [], "needs_token": [], "comparison": None,
    }


def is_ready(state: dict) -> bool:
    """Whether a flow can be confirmed: every step passed. A missing token is given on confirming.

    Args:
        state: The flow.

    Returns:
        Whether it can.

    Examples:
        >>> steps = {name: {"status": "ok"} for name in STEPS}
        >>> is_ready({"steps": {**steps, "destinations": {"status": "waiting"}}})
        True
        >>> is_ready({"steps": {**steps, "metadata": {"status": "waiting"}}})
        False
    """
    passed = {OK, WARNING}
    return all(
        state["steps"][name]["status"] in (passed | {WAITING} if name == "destinations" else passed) for name in STEPS
    )


def checks_of(recipe: dict) -> dict[str, str]:
    """How strict each check is.

    Args:
        recipe: The recipe of the record.

    Returns:
        ``skip``, ``warn`` or ``must`` by check.

    Examples:
        >>> checks_of({"checks": {"class_use": "skip"}})["class_use"], checks_of({})["class_ids"]
        ('skip', 'must')
    """
    return {**DEFAULT_CHECKS, **(recipe.get("checks") or {})}


def checks_outcome(results: Iterable[dict], strictness: dict[str, str]) -> tuple[str, str]:
    """How the checks went.

    Args:
        results: One of each check run: ``check``, ``label`` and ``ok``.
        strictness: How strict each one is.

    Returns:
        The status of the step and what to say.

    Examples:
        >>> checks_outcome([{"check": "class_ids", "label": "Classes", "ok": False}], {"class_ids": "must"})
        ('failed', 'Must pass and did not: Classes.')
        >>> checks_outcome([{"check": "class_use", "label": "Use", "ok": True}], {})
        ('ok', 'Checks passed: 1.')
    """
    results = list(results)
    failed = [r for r in results if not r["ok"]]
    blocking = [r["label"] for r in failed if strictness.get(r["check"]) == "must"]
    if blocking:
        return FAILED, f"Must pass and did not: {', '.join(blocking)}."
    if failed:
        return WARNING, f"With warnings: {', '.join(r['label'] for r in failed)}."
    return OK, f"Checks passed: {len(results)}."


def next_version(previous: str) -> str:
    """The next major version, with as many parts.

    Args:
        previous: The last version.

    Returns:
        The next one.

    Examples:
        >>> next_version("1.2.3"), next_version("v3"), next_version("final")
        ('2.0.0', '4', 'final.1')
    """
    parts = previous.strip().lstrip("vV").split(".")
    if not re.fullmatch(r"\d+", parts[0]):
        return f"{previous}.1"
    return ".".join([str(int(parts[0]) + 1), *("0" for _ in parts[1:])])


def is_newer(candidate: Optional[str], previous: Optional[str]) -> bool:
    """Whether a version comes after another.

    Args:
        candidate: The new one.
        previous: The last one, if any.

    Returns:
        Whether it does.

    Examples:
        >>> is_newer("1.10", "1.9"), is_newer("1.0", "1.0"), is_newer("1.0", None)
        (True, False, True)
    """
    if not previous:
        return bool(candidate)
    if not candidate or candidate.strip() == previous.strip():
        return False
    return highest_version([previous, candidate]) == candidate


def version_to_publish(asked: Optional[str], current: Optional[str], previous: Optional[str]) -> Optional[str]:
    """The version of the new publication.

    Args:
        asked: The one the user asked for.
        current: The one the source says.
        previous: The last published.

    Returns:
        The asked one; else that of the source if it is newer; else the next one. None if nothing says.

    Examples:
        >>> version_to_publish(None, "1.0", "1.0"), version_to_publish(None, "1.5", "1.0")
        ('2.0', '1.5')
    """
    if asked:
        return asked
    if is_newer(current, previous):
        return current
    return next_version(previous) if previous else None


def lookup_of(record: dict) -> Optional[tuple[str, str]]:
    """One identifier of the last version, enough to find the others.

    Args:
        record: The record.

    Returns:
        The repository and the identifier, or None.

    Examples:
        >>> lookup_of({"versions": [{"targets": [{"repo": "hfh", "id": "me/x"}, {"repo": "zenodo", "url": "u"}]}]})
        ('zenodo', 'u')
    """
    targets = {t["repo"]: t for t in record["versions"][-1]["targets"]} if record.get("versions") else {}
    for repo in _LOOKUP_ORDER:
        target = targets.get(repo) or {}
        identifier = target.get("id") if repo == "hfh" else target.get("url") or target.get("id")
        if identifier:
            return repo, identifier
    return None


def destinations(record: dict, found: dict) -> tuple[list[dict], list[str], list[str]]:
    """What each repository of the recipe is given for a new version.

    Args:
        record: The record.
        found: What was found of the last publication, by repository.

    Returns:
        The configurations; what stops the flow; what is only worth saying.

    Examples:
        >>> record = {"recipe": {"repos": [{"repo": "zenodo", "environment": "sandbox"}]},
        ...           "versions": [{"targets": [{"repo": "zenodo"}]}]}
        >>> destinations(record, {"zenodo": {"record_id": "7", "environment": "sandbox"}})[0][0]["existing_deposition_id"]
        '7'
        >>> destinations(record, {})[1]
        ['What was published before on zenodo was not found: a new record would be made instead of a new version.']
    """
    published = {t["repo"] for version in record.get("versions", []) for t in version["targets"]}
    configs, problems, notes = [], [], []
    for recipe in record["recipe"]["repos"]:
        cfg = {**REPO_DEFAULTS, **recipe}
        repo = cfg["repo"]
        item = found.get(repo)
        if repo in ("zenodo", "b2share"):
            if item and item.get("environment") == cfg.get("environment"):
                cfg["existing_deposition_id" if repo == "zenodo" else "existing_record_id"] = item["record_id"]
            elif repo in published:
                problems.append(
                    f"What was published before on {repo} was not found: a new record would be made instead of a new version.",
                )
            else:
                notes.append(f"First publication on {repo}.")
        elif repo not in published:
            notes.append(f"First publication on {repo}.")
        configs.append(cfg)
    return configs, problems, notes


def data_yaml_values(current: dict, mine: dict[str, Any], resolved: dict[str, str]) -> dict[str, Any]:
    """What is written in data.yaml: what it says now, with the user's changes over it.

    Args:
        current: The fields of the source.
        mine: The user's changes.
        resolved: ``source`` for the conflicts where the source's value was chosen.

    Returns:
        Each key with a value; an empty one is left out.

    Examples:
        >>> data_yaml_values({"title": "New", "homepage": None, "class_names": []},
        ...                  {"title": "Mine", "funding": "F"}, {"title": "source"})
        {'title': 'New', 'funding': 'F'}
    """
    values = {key: current.get(key) for key in DATA_YAML_KEYS}
    values.update({key: value for key, value in mine.items() if key in DATA_YAML_KEYS and resolved.get(key) != "source"})
    return {key: value for key, value in values.items() if value}
