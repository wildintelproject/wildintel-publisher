# sources — obtaining a product's raw files

A Camtrap DP from Trapper, from Agouti, from the URL of a zip or from a folder; a software application from git. Each
background fetch gets a session, from which it can be resumed.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `TrapperService` | A Camtrap DP from Trapper | `connection_defaults`, `resolve_credentials`, `save_credentials`, `test_connection`, `check_project`, `list_research_projects`, `list_classification_projects`, `list_deployments`, `fetch_package`, `start_download`, `resume_download`, `download_status` |
| `AgoutiService` | A Camtrap DP from Agouti | `connection_defaults`, `resolve_connection`, `save_connection`, `list_projects`, `fetch_package`, `start_download`, `resume_download`, `download_status` |
| `CamtrapSourceService` | A Camtrap DP from a zip or a folder | `fetch_archive`, `copy_local_source`, `start_fetch`, `resume_fetch`, `fetch_status`, `resolve_local_source` |
| `SoftwareSourceService` | A software application from git | `clone`, `start_clone`, `resume_clone`, `clone_status` |

## How it is used

```python
wiring.build_trapper().fetch_package(trapper_url=url, trapper_user=user, trapper_password=pw, project_id=1,
                                     deployment_id="r0007", output_dir=out)
wiring.build_software_source().clone("https://github.com/user/repo.git", out)
```

The `start_…` operations need a running event loop; their state is polled with the `…_status` ones.

## Credentials

A blank one takes the saved one. They are never written in a session, so resuming asks for them again (a saved one
serves). Agouti's saved key is only sent to the saved address, and not to where a download redirects.

## What it refuses

- A missing credential (`MissingCredentials`), or one the source refuses (`BadCredentials`).
- A source that can't give the product (`SourceError`).
- What is not a zip, or not a valid Camtrap DP (`InvalidProduct`).
- Resuming a session that is not an interrupted fetch of that source (`NotPrepared`), or one that is running in this
  process (`AlreadyRunning`).

## How it is made

- `domain/` — `naming.py` (folder names, defaults) and `ports.py` (the contracts and what they need).
- `application/` — `trapper.py`, `agouti.py`, `camtrapdp.py`, `software.py` and `tasks.py` (the background fetches).
- `infrastructure/` — `trapper_api.py`, `agouti_api.py`, `source_files.py`, and `git_source.py`.

What the web API takes and answers is declared in `modules/sources/infrastructure/api_schemas.py`.

The files of a package are handled through `PackageFiles` of `products`, and the sessions through `SessionsService`.

The examples of its docstrings are run by `tests/unit/sources/test_sources_examples.py`.
