"""Shared, phase-agnostic session-directory primitives.

A "session" is one wizard run's own persistent directory under
get_sessions_dir()/<task_id> — first written to as soon as its source
resolves: a Trapper/git/public-URL fetch starting in the background (see
trapper_service.py/software_service.py/camtrapdp_source_service.py's own
start_*_task), or a Local Directory resolving synchronously (see
camtrapdp_source_service.resolve_local_source) — reused unchanged through
preprocessing (the camtrapdp router's generate-metadata endpoint) and all
the way through publishing (services.publish_orchestrator), so everything
about one run lives under the same folder from the moment its source is
first picked. Local Directory mints its task_id on that very first
resolve call and keeps reusing it (see resolve_local_source's own
docstring) instead of a background task_id handed out once — it never
lingers in a "fetching" phase (resolving is synchronous: either it's
"fetched" or it "error"ed, on the very same call), but everything after
that (preprocessing, publish) treats it exactly like any other source.

The manifest (session.json) is additive across phases — writing one
phase's own section (`fetch`, `preprocessing`, or publish_orchestrator's own
flat fields) never erases another phase's already-written section, since
every writer here starts from whatever's already on disk (see
read_manifest) and merges its own updates into it.

Never writes credentials: see scrub_secrets — every caller must scrub its
own secrets (Trapper's username/password, a repo's token/password) BEFORE
handing a dict to one of the write_*_phase functions below. Resuming an
interrupted session always requires the user to re-supply them by hand.

The whole session_dir is deleted only once a session's own "phase" field
reaches the literal "done" — only publish_orchestrator ever writes that,
once the whole run succeeds (see list_sessions/its own success path).
"status" is NOT that signal: every phase's own writer (write_fetch_phase/
write_preprocessing_phase/publish_orchestrator's own manifest writer)
reuses "status" to mean "this particular phase's own operation just
succeeded/failed/is running", so a "fetched" or "preprocessed" session
sits on disk with status == "done" for as long as the user hasn't moved on
to the next phase yet — that's on purpose, for the web app's "resume
this?" screen (see services.publish_orchestrator's own docstring for the
publish-phase resume mechanics this module underlies)."""
from __future__ import annotations

import re
from typing import Any

FINISHED_PHASE = "done"

# No dots nor separators: an id names a folder inside the sessions folder, and discarding a session removes it whole.
_ID = re.compile(r"[0-9A-Za-z][0-9A-Za-z_-]{0,127}")


def is_session_id(task_id: str) -> bool:
    return bool(_ID.fullmatch(task_id))


def scrub_secrets(cfg: dict, secret_keys: set[str]) -> dict:
    return {k: v for k, v in cfg.items() if k not in secret_keys}


def with_fetch_phase(
    existing: dict[str, Any], *, task_id: str, now: str, product_type: str, source_type: str, fetch: dict,
    status: str, error: str | None,
) -> dict[str, Any]:
    """The manifest while the source's fetch is in progress, has failed or has just finished."""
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
    return {
        **existing,
        "phase": "preprocessed" if status == "done" else "preprocessing",
        "status": status,
        "error": error,
        "preprocessing": {"status": status, **choices},
    }


def is_finished(manifest: dict[str, Any]) -> bool:
    """Whether the whole run is over — said by "phase", never by "status" (see this module's docstring)."""
    return manifest.get("phase") == FINISHED_PHASE
