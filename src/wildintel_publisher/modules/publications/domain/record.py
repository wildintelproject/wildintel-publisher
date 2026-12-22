"""The rules of the record of a published product. A record is a plain dict:

``id``, ``product_type``, ``title``, ``sandbox``, ``source`` (``kind`` and ``params``, or None), ``changes`` (by section:
{field: {"value", "source"}}), ``options`` (of the preparation), ``versions`` (``version``, ``published_at``,
``counts``, ``targets``), ``created_at`` and ``updated_at``.

A target is one repository of one version: ``repo``, ``id``, ``environment``, ``url``, ``doi`` and ``pid``."""
from __future__ import annotations

from typing import Any, Iterable, Optional
from urllib.parse import urlsplit, urlunsplit

SECTIONS = ("datapackage", "data_yaml", "metadata")
# What belongs to one version and is never carried over to the next one.
PER_VERSION = {"version"}
DATAPACKAGE_KEYS = ("name", "title", "description", "homepage")
DATA_YAML_KEYS = (
    "title", "description", "homepage", "funding", "acknowledgements", "license", "authors", "publisher", "copyright_holders",
    "acquisition", "annotation", "inclusion_criteria", "preprocessing", "limitations", "usage", "related_publications", "contact", "language", "grants",
)
METADATA_KEYS = ("title", "description", "license", "authors", "homepage")
# How the source was asked, not which source it is.
_NOT_CONNECTION = {"clear_cache"}
_OPTIONS = ("anonymize_coordinates", "coordinate_decimals", "randomize_media_ids", "media_id_domain")
# What each configuration calls the earlier publication a new version follows.
_PREVIOUS_ID = {"zenodo": "existing_deposition_id", "b2share": "existing_record_id", "gbif": "dataset_key"}


def clean(value: Any) -> Any:
    """A value without what says nothing, so that two ways of leaving something empty are the same.

    Args:
        value: Any value read from a file or sent by a form.

    Returns:
        It, with no None, empty text, empty list or empty dict inside; None if nothing is left.

    Examples:
        >>> clean({"name": " Ana ", "affiliation": "", "tags": []}), clean("")
        ({'name': 'Ana'}, None)
    """
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, dict):
        return {k: c for k, v in value.items() if (c := clean(v)) is not None} or None
    if isinstance(value, list):
        return [c for v in value if (c := clean(v)) is not None] or None
    return value


def values_of(section: str, fields: dict) -> dict[str, Any]:
    """The fields of a section that a user's change is kept for.

    The contributors of a datapackage are told apart: the publisher, the rights holder and the role of each of the others.

    Args:
        section: ``datapackage``, ``data_yaml`` or ``metadata``.
        fields: As read from the product.

    Returns:
        Each field, None when it is empty.

    Examples:
        >>> v = values_of("datapackage", {"title": "T", "contributors": [{"title": "Uni", "role": "publisher"},
        ...                                                            {"title": "Ana", "role": "contributor"}]})
        >>> v["publisher"], v["roles"], v["homepage"]
        ('Uni', {'Ana': 'contributor'}, None)
    """
    keys = {"datapackage": DATAPACKAGE_KEYS, "data_yaml": DATA_YAML_KEYS, "metadata": METADATA_KEYS}[section]
    values = {key: clean(fields.get(key)) for key in keys}
    if section == "datapackage":
        contributors = [c for c in fields.get("contributors") or [] if isinstance(c, dict)]
        for role, key in (("publisher", "publisher"), ("rightsHolder", "rights_holder")):
            values[key] = clean(next((c.get("title") for c in contributors if c.get("role") == role), None))
        values["roles"] = clean({
            str(c.get("title") or c.get("email")): c.get("role") for c in contributors
            if c.get("role") not in ("publisher", "rightsHolder") and (c.get("title") or c.get("email"))
        })
    return values


def changes_between(source: dict, final: dict) -> dict[str, dict]:
    """What the user changed: the fields whose published value is not the one the source had.

    Args:
        source: The values the source had before they were edited; only these fields can have changed.
        final: The values published.

    Returns:
        {field: {"value": published, "source": the source's}}.

    Examples:
        >>> changes_between({"title": "P12", "name": "n", "version": "1"}, {"title": "Lynx", "name": "n", "version": "2"})
        {'title': {'value': 'Lynx', 'source': 'P12'}}
    """
    return {
        field: {"value": final.get(field), "source": was}
        for field, was in source.items() if field not in PER_VERSION and final.get(field) != was
    }


def overlay(changes: dict[str, dict], current: dict) -> tuple[dict[str, Any], list[dict]]:
    """Puts the user's changes over what the source gives now.

    The user's value wins. Where the source has changed too since the user edited it, that is told.

    Args:
        changes: See ``changes_between``.
        current: The values of the source now.

    Returns:
        The values to apply, and the conflicts: ``field``, ``yours``, ``theirs`` and ``was``.

    Examples:
        >>> overlay({"title": {"value": "Lynx", "source": "P12"}}, {"title": "Census"})
        ({'title': 'Lynx'}, [{'field': 'title', 'yours': 'Lynx', 'theirs': 'Census', 'was': 'P12'}])
        >>> overlay({"title": {"value": "Lynx", "source": "P12"}}, {"title": "P12"})
        ({'title': 'Lynx'}, [])
    """
    values = {field: change["value"] for field, change in changes.items()}
    conflicts = [
        {"field": field, "yours": change["value"], "theirs": current.get(field), "was": change["source"]}
        for field, change in changes.items()
        if current.get(field) not in (change["source"], change["value"])
    ]
    return values, conflicts


# What of the configuration of a repository is needed to publish there again. Nothing else is kept: no credential can slip in.
RECIPE_KEYS = (
    "repo", "output_dir", "mirror_images", "output_mode", "repo_id", "private", "environment", "communities", "community_id",
    "fit_archive_size", "max_zip_file", "min_image_edge", "archive_url", "publishing_organization_key", "installation_key",
    "registry_language", "timeout",
)


def recipe_of(
    previous: Optional[dict], configs: Iterable[dict], *, primary_doi_source: Optional[str], checks: Optional[dict],
    same_version: bool,
) -> dict:
    """What is needed to publish again the same way.

    Args:
        previous: The recipe the record had.
        configs: The configuration of each repository of the run, in order.
        primary_doi_source: The main DOI.
        checks: How strict each check was, if the run said.
        same_version: Whether the run completes the last version, as when only what failed is tried again.

    Returns:
        ``repos``, ``primary_doi_source`` and ``checks``.

    Examples:
        >>> first = recipe_of(None, [{"repo": "hfh", "repo_id": "me/x", "token": "t"}, {"repo": "zenodo"}],
        ...                   primary_doi_source="zenodo", checks={"class_ids": "must"}, same_version=False)
        >>> first["repos"], first["checks"]
        ([{'repo': 'hfh', 'repo_id': 'me/x'}, {'repo': 'zenodo'}], {'class_ids': 'must'})
        >>> again = recipe_of(first, [{"repo": "zenodo", "environment": "sandbox"}], primary_doi_source=None,
        ...                   checks=None, same_version=True)
        >>> [r["repo"] for r in again["repos"]], again["primary_doi_source"], again["checks"]
        (['hfh', 'zenodo'], 'zenodo', {'class_ids': 'must'})
    """
    previous = previous or {}
    repos = [{key: cfg[key] for key in RECIPE_KEYS if cfg.get(key) is not None} for cfg in configs]
    if same_version:
        new = {repo["repo"]: repo for repo in repos}
        merged = [new.pop(repo["repo"], repo) for repo in previous.get("repos", [])]
        repos = merged + list(new.values())
    return {
        "repos": repos,
        "primary_doi_source": primary_doi_source or (previous.get("primary_doi_source") if same_version else None),
        "checks": checks or previous.get("checks") or {},
    }


def without_credentials(url: str) -> str:
    """An address without the user and password some write inside it.

    Args:
        url: The address; what is not one is given as it is.

    Returns:
        It, without them.

    Examples:
        >>> without_credentials("https://me:token@example.org/repo.git")
        'https://example.org/repo.git'
        >>> without_credentials("git@example.org:me/repo.git")
        'git@example.org:me/repo.git'
    """
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or "@" not in parts.netloc:
        return url
    return urlunsplit(parts._replace(netloc=parts.netloc.rsplit("@", 1)[1]))


def source_of(manifest: dict) -> Optional[dict]:
    """Where the product of a session came from, with no credential: the session never holds one.

    Args:
        manifest: The session.

    Returns:
        ``kind`` and ``params``, or None if the session does not say.

    Examples:
        >>> source_of({"source_type": "git", "fetch": {"params": {"url": "u", "clear_cache": True}}})
        {'kind': 'git', 'params': {'url': 'u'}}
        >>> source_of({}) is None
        True
    """
    kind, fetch = manifest.get("source_type"), manifest.get("fetch")
    if not kind or not fetch:
        return None
    params = {k: v for k, v in (fetch.get("params") or {}).items() if k not in _NOT_CONNECTION}
    if isinstance(params.get("url"), str):
        params["url"] = without_credentials(params["url"])
    return {"kind": kind, "params": params}


def options_of(manifest: dict) -> dict:
    """The options of the preparation of a session.

    Args:
        manifest: The session.

    Returns:
        Those it says.

    Examples:
        >>> options_of({"preprocessing": {"status": "done", "coordinate_decimals": 2}})
        {'coordinate_decimals': 2}
    """
    chosen = manifest.get("preprocessing") or {}
    return {key: chosen[key] for key in _OPTIONS if key in chosen}


def _last_segment(url: Optional[str]) -> Optional[str]:
    """The last part of an address.

    Args:
        url: The address.

    Returns:
        It, or None.
    """
    return url.rstrip("/").rsplit("/", 1)[-1] if url else None


def targets_of(configs: Iterable[dict], statuses: dict[str, dict]) -> list[dict]:
    """What a run released: the repositories that finished.

    Args:
        configs: The configuration of each repository.
        statuses: The state of each one.

    Returns:
        A target for each.

    Examples:
        >>> targets_of([{"repo": "zenodo", "environment": "sandbox"}, {"repo": "hfh", "repo_id": "me/x"}],
        ...            {"zenodo": {"status": "done", "repo_url": "https://sandbox.zenodo.org/records/7", "doi": "d"},
        ...             "hfh": {"status": "error"}})
        [{'repo': 'zenodo', 'id': '7', 'environment': 'sandbox', 'url': 'https://sandbox.zenodo.org/records/7', 'doi': 'd', 'pid': None}]
    """
    targets = []
    for cfg in configs:
        repo = cfg["repo"]
        status = statuses.get(repo) or {}
        if status.get("status") != "done":
            continue
        url = status.get("repo_url")
        targets.append({
            "repo": repo,
            "id": cfg.get("repo_id") if repo == "hfh" else _last_segment(url),
            "environment": None if repo == "hfh" else (cfg.get("environment") or "sandbox"),
            "url": url, "doi": status.get("doi"), "pid": status.get("pid"),
        })
    return targets


def is_sandbox(targets: Iterable[dict]) -> bool:
    """Whether a publication was a rehearsal: it reached repositories with a sandbox, and only their sandbox.

    Hugging Face Hub has none, so it does not count either way.

    Args:
        targets: What was published.

    Returns:
        Whether it was.

    Examples:
        >>> is_sandbox([{"environment": "sandbox"}, {"environment": None}]), is_sandbox([{"environment": None}])
        (True, False)
    """
    environments = {t.get("environment") for t in targets} - {None}
    return environments == {"sandbox"}


def _keys(targets: Iterable[dict]) -> set[tuple]:
    """What identifies each target.

    Args:
        targets: The targets.

    Returns:
        (repository, environment, id) of those with an id.
    """
    return {(t["repo"], t.get("environment"), str(t["id"])) for t in targets if t.get("id")}


def follows(record: dict, targets: list[dict], configs: Iterable[dict] = ()) -> bool:
    """Whether a publication is a new version of what a record keeps: it reaches the same dataset or record of a
    repository, or follows one of them.

    Args:
        record: The record.
        targets: What was published.
        configs: How it was asked, which says the earlier publication each repository follows.

    Returns:
        Whether it is.

    Examples:
        >>> record = {"versions": [{"targets": [{"repo": "zenodo", "environment": "sandbox", "id": "7"}]}]}
        >>> follows(record, [{"repo": "zenodo", "environment": "sandbox", "id": "8"}],
        ...         [{"repo": "zenodo", "environment": "sandbox", "existing_deposition_id": "7"}])
        True
        >>> follows(record, [{"repo": "zenodo", "environment": "production", "id": "7"}])
        False
    """
    known = _keys(t for version in record.get("versions") or [] for t in version.get("targets") or [])
    previous = {
        (cfg["repo"], cfg.get("environment") or "sandbox", str(cfg[_PREVIOUS_ID[cfg["repo"]]]))
        for cfg in configs if cfg.get("repo") in _PREVIOUS_ID and cfg.get(_PREVIOUS_ID[cfg["repo"]])
    }
    return bool(known & (_keys(targets) | previous))


def with_version(record: dict, version: dict) -> dict:
    """A record with one more publication.

    The same version published again, as when only what failed is retried, adds its targets to the one there is.

    Args:
        record: The record.
        version: ``version``, ``published_at``, ``counts`` and ``targets``.

    Returns:
        A new record.

    Examples:
        >>> r = with_version({"versions": []}, {"version": "1", "targets": [{"repo": "hfh"}]})
        >>> r = with_version(r, {"version": "1", "targets": [{"repo": "gbif"}]})
        >>> len(r["versions"]), [t["repo"] for t in r["versions"][0]["targets"]]
        (1, ['hfh', 'gbif'])
    """
    versions = list(record.get("versions") or [])
    if versions and versions[-1].get("version") == version.get("version"):
        last = versions[-1]
        repos = {t["repo"] for t in version["targets"]}
        targets = [t for t in last["targets"] if t["repo"] not in repos] + version["targets"]
        versions[-1] = {**last, **version, "targets": targets}
    else:
        versions.append(version)
    return {**record, "versions": versions}
