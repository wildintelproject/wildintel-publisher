"""Shared, phase-agnostic session-directory primitives.

A "session" is one wizard run's own persistent directory under
get_sessions_dir()/<task_id> — first written to as soon as its source
resolves: a Trapper/git/public-URL fetch starting in the background (see
the sources' application/ sources/application/camtrapdp.py's own
start_*_task), or a Local Directory resolving synchronously (see
CamtrapSourceService.resolve_local_source) — reused unchanged through
preprocessing (the camtrapdp router's generate-metadata endpoint) and all
the way through publishing (PublishingService), so everything
about one run lives under the same folder from the moment its source is
first picked. Local Directory mints its task_id on that very first
resolve call and keeps reusing it (see resolve_local_source's own
docstring) instead of a background task_id handed out once — it never
lingers in a "fetching" phase (resolving is synchronous: either it's
"fetched" or it "error"ed, on the very same call), but everything after
that (preprocessing, publish) treats it exactly like any other source.

The manifest (session.json) is additive across phases — writing one
phase's own section (`fetch`, `preprocessing`, or PublishingService's own
flat fields) never erases another phase's already-written section, since
every writer here starts from whatever's already on disk (see
read_manifest) and merges its own updates into it.

Never writes credentials: see scrub_secrets — every caller must scrub its
own secrets (Trapper's username/password, a repo's token/password) BEFORE
handing a dict to one of the write_*_phase functions below. Resuming an
interrupted session always requires the user to re-supply them by hand.

The whole session_dir is deleted only once a session's own "phase" field
reaches the literal "done" — only PublishingService ever writes that,
once the whole run succeeds (see list_sessions/its own success path).
"status" is NOT that signal: every phase's own writer (write_fetch_phase/
write_preprocessing_phase/PublishingService's own manifest writer)
reuses "status" to mean "this particular phase's own operation just
succeeded/failed/is running", so a "fetched" or "preprocessed" session
sits on disk with status == "done" for as long as the user hasn't moved on
to the next phase yet — that's on purpose, for the web app's "resume
this?" screen (see PublishingService's own docstring for the
publish-phase resume mechanics this module underlies)."""
from __future__ import annotations

import re
from typing import Any

FINISHED_PHASE = "done"

# No dots nor separators: an id names a folder inside the sessions folder, and discarding a session removes it whole.
_ID = re.compile(r"[0-9A-Za-z][0-9A-Za-z_-]{0,127}")


def is_session_id(task_id: str) -> bool:
    """Whether a text can be the id of a session, and so the name of a folder inside the sessions folder.

    Args:
        task_id: The id asked for.

    Returns:
        True for letters, digits, ``_`` and ``-``, up to 128, starting with a letter or a digit.

    Examples:
        >>> is_session_id("3f2a-01"), is_session_id("../other"), is_session_id("")
        (True, False, False)
    """
    return bool(_ID.fullmatch(task_id))


def scrub_secrets(cfg: dict, secret_keys: set[str]) -> dict:
    """A configuration without its secrets, to be kept in a manifest.

    Args:
        cfg: The configuration.
        secret_keys: The keys that must not be written.

    Returns:
        A new dict without them.

    Examples:
        >>> scrub_secrets({"url": "u", "password": "p"}, {"password"})
        {'url': 'u'}
    """
    return {k: v for k, v in cfg.items() if k not in secret_keys}


def with_fetch_phase(
    existing: dict[str, Any], *, task_id: str, now: str, product_type: str, source_type: str, fetch: dict,
    status: str, error: str | None,
) -> dict[str, Any]:
    """The manifest while the fetch of the source is in progress, has failed or has just finished.

    Args:
        existing: The manifest as it is; empty for a new session. What other phases wrote is kept.
        task_id: The id of the session.
        now: The time, kept as ``created_at`` if the session had none.
        product_type: The type of the product.
        source_type: The type of its source.
        fetch: What the fetch was asked, with no secrets.
        status: How the fetch goes; ``done`` means the phase is ``fetched``.
        error: Why it failed, if it did.

    Returns:
        A new manifest.

    Examples:
        >>> m = with_fetch_phase({}, task_id="a1", now="2026-12-01T09:00:00", product_type="yolo", source_type="local",
        ...                      fetch={}, status="done", error=None)
        >>> m["phase"], m["created_at"]
        ('fetched', '2026-12-01T09:00:00')
    """
    return {
        **existing,
        "task_id": task_id,
        "created_at": existing.get("created_at") or now,
        "phase": "fetched" if status == "done" else "fetching",
        "status": status,
        "error": error,
        "product_type": product_type,
        "source_type": source_type,
        "fetch": fetch,
    }


def with_preprocessing_phase(existing: dict[str, Any], *, status: str, error: str | None, choices: dict) -> dict[str, Any]:
    """The manifest with how the preprocessing goes.

    Args:
        existing: The manifest as it is.
        status: How the preprocessing goes; ``done`` means the phase is ``preprocessed``.
        error: Why it failed, if it did.
        choices: What was chosen for it.

    Returns:
        A new manifest.

    Examples:
        >>> m = with_preprocessing_phase({"phase": "fetched"}, status="error", error="boom", choices={"anonymize": True})
        >>> m["phase"], m["preprocessing"]
        ('preprocessing', {'status': 'error', 'anonymize': True})
    """
    return {
        **existing,
        "phase": "preprocessed" if status == "done" else "preprocessing",
        "status": status,
        "error": error,
        "preprocessing": {"status": status, **choices},
    }


def is_finished(manifest: dict[str, Any]) -> bool:
    """Whether the whole run is over: said by ``phase``, never by ``status`` (see the docstring of this module).

    Args:
        manifest: The manifest.

    Returns:
        True when its phase is ``done``.

    Examples:
        >>> is_finished({"phase": "done"}), is_finished({"phase": "fetched", "status": "done"})
        (True, False)
    """
    return manifest.get("phase") == FINISHED_PHASE
