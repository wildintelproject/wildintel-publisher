# sources — obtaining a product's raw files

A Camtrap DP from Trapper, from Agouti, from the URL of a zip or from a folder; a software application from git. Each background fetch
gets a session, from which it can be resumed.

## Its contract

| Contract | Operations |
|---|---|
| `TrapperService` | `connection_defaults`, `resolve_credentials`, `save_credentials`, `test_connection`, `check_project`, `list_research_projects`, `list_classification_projects`, `list_deployments`, `fetch_package`, `start_download`, `resume_download`, `download_status` |
| `AgoutiService` | `connection_defaults`, `resolve_connection`, `save_connection`, `list_projects`, `fetch_package`, `start_download`, `resume_download`, `download_status` |
| `CamtrapSourceService` | `fetch_archive`, `copy_local_source`, `start_fetch`, `resume_fetch`, `fetch_status`, `resolve_local_source` |
| `SoftwareSourceService` | `clone`, `start_clone`, `resume_clone`, `clone_status` |

```python
wiring.build_trapper().fetch_package(trapper_url=url, trapper_user=user, trapper_password=pw, project_id=1,
                                     deployment_id="r0007", output_dir=out)
wiring.build_software_source().clone("https://github.com/user/repo.git", out)
```

## How it is made

- `domain/` — `naming.py` (folder names, defaults) and `ports.py` (the three contracts and what they need).
- `application/` — `trapper.py`, `agouti.py`, `camtrapdp.py`, `software.py` and `tasks.py` (the background fetches).
- `infrastructure/` — `trapper_api.py`, `agouti_api.py`, `source_files.py` and `git_source.py`.

The files of a package are handled through `PackageFiles` of `products`, and the sessions through `SessionsService`.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
