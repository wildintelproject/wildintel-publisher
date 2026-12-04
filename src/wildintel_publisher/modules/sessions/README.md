# sessions — one wizard run each, resumable

A folder per run under the sessions folder of the settings, with a `session.json` that each phase (fetch, preprocessing,
publication) adds its part to. It never holds credentials. See `domain/manifest.py`.

## Its contract

| Contract | Operations |
|---|---|
| `SessionsService` | `new_task_id`, `session_dir`, `read_manifest`, `write_manifest`, `write_fetch_phase`, `write_preprocessing_phase`, `list_sessions`, `discard_session` |

```python
sessions = wiring.build_sessions()
task_id = sessions.new_task_id()
sessions.write_fetch_phase(task_id, product_type="yolo", source_type="local", fetch=fetch, status="done", error=None)
sessions.list_sessions()   # the unfinished ones
```

A router asks for it as `FromDishka[SessionsService]`.

## How it is made

- `domain/` — `manifest.py` (what each phase writes, when a session is finished) and `ports.py` (`SessionsService`, `KeptSessions`).
- `application/use_cases.py` — `SessionsUseCases`.
- `infrastructure/session_files.py` — `SessionFiles`.
