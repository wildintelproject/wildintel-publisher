# sessions — one wizard run each, resumable

A folder per run under the sessions folder of the settings, with a `session.json` that each phase (fetch, preprocessing, publication) adds its
part to, without erasing what the others wrote. Everything about one run lives in that folder, from the moment its source is picked until it is
published, when it is removed.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `SessionsService` | The sessions: their ids, folders and manifests, and which are unfinished | `new_task_id`, `session_dir`, `read_manifest`, `write_manifest`, `write_fetch_phase`, `write_preprocessing_phase`, `list_sessions`, `claim`, `discard_session` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

A router asks for it as `FromDishka[SessionsService]`. From Python:

```python
sessions = wiring.build_sessions()
task_id = sessions.new_task_id()
sessions.write_fetch_phase(task_id, product_type="yolo", source_type="local", fetch=fetch, status="done", error=None)
sessions.list_sessions()   # the unfinished ones
```

## The manifest

| `phase` | |
|---|---|
| `fetching`, `fetched` | The source is being brought, or is here. |
| `preprocessing`, `preprocessed` | The package is being prepared, or is ready. |
| `done` | The publication succeeded: the session is over, and is removed. |

`status` says how the operation of the current phase goes, never whether the run is over: a `fetched` session has `status` `done` while the user
has not moved on. A manifest **never holds credentials** (`scrub_secrets`): resuming asks for them again.

## One work at a time

A publication or a download claims its session (`claim`) while it goes, with a file lock in `.locks/` of the sessions folder, so that a
second instance of the app cannot start it again nor discard it. The system frees the lock if the process dies.

## What it refuses

`AlreadyRunning` — claiming or discarding a session that is claimed.

`InvalidSessionId` — a text that is not the id of a session, and could name a folder outside the sessions folder. Reading or discarding one does
nothing instead. A `session.json` that cannot be read counts as none.

## How it is made

- `domain/` — plain Python: `manifest.py` (what each phase writes, when a session is finished) and `ports.py` (`SessionsService`,
  `KeptSessions`, `InvalidSessionId`).
- `application/use_cases.py` — `SessionsUseCases`.
- `infrastructure/session_files.py` — `SessionFiles`, which writes each manifest whole or not at all and locks the sessions.

The examples of the docstrings are run by `tests/unit/sessions/test_sessions_examples.py`.
