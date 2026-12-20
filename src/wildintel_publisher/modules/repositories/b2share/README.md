# b2share — publishing on B2SHARE (EUDAT)

Prepares a product as a B2SHARE record, uploads it to a draft and submits it for the review of a community, which is what publishes it; later
writes its DOI or PID in a Hugging Face Hub dataset. `trng-b2share.eudat.eu` is for tests, `b2share.eudat.eu` for real.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `B2ShareService` | The connection, the publication of a record step by step or in the background, and its PID | `connection_defaults`, `resolve_token`, `save_config`, `test_token`, `search_records`, `download_draft_files`, `prepare`, `write_readme`, `upload`, `release`, `record_environment`, `cite_pid`, `sync_pid`, `publish_pid_to_hfh`, `copy_prepared_output`, `start_publish`, `publish_status` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The web app (`/api/b2share/…`) and the command line (`b2share …`) use it. From Python:

```python
b2share = wiring.build_b2share()
b2share.prepare(input_dir=product_dir, output_dir=record_dir, metadata=settings.B2SHARE)
b2share.upload(record_dir, token=token, environment="sandbox", community_id=community, hfh_repo_id=None)
b2share.release(record_dir, token=token)
```

`upload` leaves `b2share_record.json` in the folder of the record: the next steps read the draft from it, and uploading again reuses it.
`start_publish` runs the steps in the background; the tasks are kept in memory.

## What differs from Zenodo

- **A community is required**, and nothing is published without its review: the DOI or PID may not be there until a moderator accepts the
  record. `sync_pid` and `publish_pid_to_hfh` do nothing until then.
- **A record takes at most 100 files**, so the images of a self-contained record go in a zip.

## What it refuses

| Error | When |
|---|---|
| `MissingCredentials` | There is no token. |
| `BadCredentials` | B2SHARE rejects the token. |
| `NotPrepared` | There is no product, no record, or no export to write the PID in. |
| `AlreadyPublished` | The record of the folder is published and cannot be changed. |
| `LimitExceeded` | The record is over a limit of B2SHARE or of the settings. |
| `RepositoryError` | B2SHARE answers with an error. |

## How it is made

- `domain/` — plain Python: `record.py` (what a record is told and answers) and `ports.py` (`B2ShareService`, `B2ShareApi`,
  `B2ShareConfig`, `RecordLimits`).
- `application/use_cases.py` — `B2ShareUseCases`.
- `infrastructure/` — `b2share_api.py` (`HttpB2ShareApi`).

What the web API takes and answers is declared in `modules/repositories/b2share/infrastructure/api_schemas.py`.

The files and documents of the product are built through `ProductExport` of `products`.

The examples of the docstrings are run by `tests/unit/b2share/test_b2share_examples.py`.
