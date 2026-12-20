# publishing — one product to several repositories

Uploads everywhere, crosses the DOIs, then releases; an interrupted run can be resumed. Also finds the latest version of
an already published dataset.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `PublishingService` | All that publishing offers | `prepare_repos`, `start`, `resume`, `cancel`, `status`, `unfinished_sessions`, `discard_session`, `keep_report`, `collect_identifiers`, `populate`, `find_previous_version` |

Its ports are `PublicationFiles` (the folders of a run), `PublishedRepositories` (reading what is published) and
`PublishingConfig` (the settings).

## How it is used

```python
publishing = wiring.build_publishing()
repos = publishing.prepare_repos(chosen, version="1.0", timeout=None, dry_run=True, input_dir=product_dir)
task_id = publishing.start(input_dir=product_dir, repos=repos, primary_doi_source="zenodo", dry_run=True)
publishing.status(task_id)
```

`start` and `resume` need a running event loop.

## The phases of a run

1. **Uploading** — each repository, in order, prepares and uploads its files without releasing them.
2. **Crossing** — each one cites the DOIs the others reserved, and is uploaded again if that changed it.
3. **Closing** — the output folders are filled and everything is released. Nothing is released before this.

The state is kept in a session, without secrets, which is removed only when the run finishes. In a dry run everything is
done but what publishes.

When a run that is not a dry one ends, what was released is kept in the record of published products (`publications`),
before the session is removed. If that fails, the publication stands and the status says why in `record_error`.

## What it refuses

- Starting, resuming or discarding a run that is going already in this process (`AlreadyRunning`).
- GBIF listed before Hugging Face (`InvalidRequest`).
- A type of product a repository does not take (`NotAccepted`).
- A missing field (`InvalidValue`) or credential (`MissingCredentials`).
- Resuming what is not an interrupted publication (`NotPrepared`), or with other repositories (`InvalidRequest`).

## How it is made

- `domain/` — `plan.py` (what each repository accepts, states, dry run), `doi.py`, `previous.py` and `ports.py`.
- `application/` — `publish.py` (the contract and the run), one file per phase (`uploading.py`, `crossing.py`,
  `closing.py`), `repositories.py` (what each repository does), `configuration.py`, `copies.py`, `job.py`, `doi.py`,
  `session_files.py` and `previous_version.py`.
- `infrastructure/` — `publication_files.py`, and `published.py`.

What the web API takes and answers is declared in `modules/publishing/infrastructure/api_schemas.py`.

It uses the contracts of `hfh`, `zenodo`, `b2share`, `gbif`, `sessions`, `reports`, `products` and `publications`.

The examples of its docstrings are run by `tests/unit/publishing/test_publishing_examples.py`.
