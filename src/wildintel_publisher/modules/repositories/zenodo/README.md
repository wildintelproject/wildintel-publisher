# zenodo — publishing on Zenodo

Prepares a product as a Zenodo record, uploads it to a deposition and publishes it, which gives it a permanent DOI; later writes that DOI in a
Hugging Face Hub dataset. `sandbox.zenodo.org` is for tests (no real DOI), `zenodo.org` for real.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `ZenodoService` | The connection, the publication of a record step by step or in the background, and its DOI | `connection_defaults`, `resolve_token`, `save_config`, `test_token`, `search_depositions`, `download_files`, `prepare`, `write_readme`, `upload`, `release`, `record_environment`, `cite_doi`, `sync_doi`, `publish_doi_to_hfh`, `copy_prepared_output`, `start_publish`, `publish_status` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The web app (`/api/zenodo/…`) and the command line (`zenodo …`) use it. From Python:

```python
zenodo = wiring.build_zenodo()
zenodo.prepare(input_dir=product_dir, output_dir=record_dir, metadata=settings.ZENODO)
zenodo.upload(record_dir, token=token, environment="sandbox", communities=None, hfh_repo_id=None)
zenodo.release(record_dir, token=token)
```

`upload` leaves `zenodo_record.json` in the folder of the record: the next steps read the deposition from it, and uploading again reuses it.
`start_publish` runs the steps in the background; the tasks are kept in memory.

## Where the images go

| Way | |
|---|---|
| Self-contained | In a zip of the record, shrunk if it would pass the limit of a file. The default for a Camtrap DP without a Hugging Face dataset. |
| Linked | `media.csv` points to a dataset of Hugging Face Hub (`hfh_repo_id`). |
| As they came | Neither: the references are left alone. |

## What it refuses

| Error | When |
|---|---|
| `MissingCredentials` | There is no token. |
| `BadCredentials` | Zenodo rejects the token. |
| `NotPrepared` | There is no product, no record, or no published DOI to sync. |
| `AlreadyPublished` | The deposition is published and cannot be changed. |
| `LimitExceeded` | The record is over a limit of Zenodo or of the settings. |
| `RepositoryError` | Zenodo answers with an error. |

## How it is made

- `domain/` — plain Python: `deposit.py` (what a deposition is told and answers) and `ports.py` (`ZenodoService`, `ZenodoApi`,
  `ZenodoConfig`, `RecordLimits`).
- `application/use_cases.py` — `ZenodoUseCases`.
- `infrastructure/` — `zenodo_api.py` (`HttpZenodoApi`).

What the web API takes and answers is declared in `modules/repositories/zenodo/infrastructure/api_schemas.py`.

The files and documents of the product are built through `ProductExport` of `products`.

The examples of the docstrings are run by `tests/unit/zenodo/test_zenodo_examples.py`.
