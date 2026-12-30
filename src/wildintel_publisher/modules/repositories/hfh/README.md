# hfh — publishing on Hugging Face Hub

Builds the export of a product as a dataset repository, uploads it, tags the version and makes it public; later writes in it the DOI or PID
other repositories gave the dataset. Hugging Face Hub makes no DOI of its own. The product is not obtained here: it comes from a source, with
its `metadata.json`.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `HFHService` | The connection, the publication of a dataset step by step or in the background, and what is done after | `connection_defaults`, `resolve_token`, `save_config`, `test_token`, `repo_exists`, `list_my_datasets`, `tag_exists`, `prepare`, `write_readme`, `upload`, `tag_release`, `release`, `copy_prepared_output`, `download_repo`, `sync_in_repo`, `page_of`, `start_publish`, `publish_status` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The web app (`/api/hfh/…`) and the command line (`hfh …`) use it. From Python:

```python
hfh = wiring.build_hfh()
hfh.prepare(input_dir=product_dir, output_dir=export_dir, metadata=settings.HFH)
hfh.upload(export_dir, repo_id="org/dataset", token=token)
hfh.tag_release(repo_id="org/dataset", token=token, version="1.0")
hfh.release(repo_id="org/dataset", token=token)
```

## The steps of a publication

| Step | What it does |
|---|---|
| `prepare` | Builds the export in a folder: the files of the product, `README.md`, `CITATION.cff`, `LICENSE` and checksums. |
| `upload` | One commit after which the repository holds exactly the export. Not tagged, so other repositories' DOIs can be written in first. |
| `tag_release` | Tags the version: from then on it is closed. |
| `release` | Makes the repository public and checks it without a token. |

`start_publish` runs the four in the background; its status says the `stage` (`preparing`, `uploading`, `releasing`, `done`). The tasks are
kept in memory: they are gone when the app restarts.

The token is the one given, else `HF_TOKEN`, else the saved one.

## What it refuses

| Error | When |
|---|---|
| `MissingCredentials` | There is no token. |
| `InvalidRequest` | The repository id has no owner. |
| `NotPrepared` | There is no product to prepare, or a published repository has no `CITATION.cff`. |
| `AlreadyPublished` | The version is already tagged: bump it in `metadata.json`. |
| `RepositoryError` | The Hub refuses the token, or the creation, the upload, the tag or the check of access fails. |

## How it is made

- `domain/` — plain Python: `repository.py` (what the repository holds) and `ports.py` (`HFHService`, `Hub`, `ExportFiles`, `HFHConfig`).
- `application/use_cases.py` — `HFHUseCases`.
- `infrastructure/` — `hub.py` (`HuggingFaceHub`), `export_files.py` (`DiskExportFiles`).

What the web API takes and answers is declared in `modules/repositories/hfh/infrastructure/api_schemas.py`.

The files and documents of the product are built through `ProductExport` of `products`.

The examples of the docstrings are run by `tests/unit/hfh/test_hfh_examples.py`.
