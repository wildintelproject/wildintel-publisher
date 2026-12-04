# publishing — one product to several repositories

Uploads everywhere, crosses the DOIs, then releases; an interrupted run can be resumed. Also finds the latest version of
an already published dataset.

## Its contract

| Contract | Operations |
|---|---|
| `PublishingService` | `start`, `resume`, `cancel`, `status`, `unfinished_sessions`, `discard_session`, `keep_report`, `collect_identifiers`, `populate`, `find_previous_version` |

```python
publishing = wiring.build_publishing()
task_id = publishing.start(input_dir=product_dir, repos=repos, primary_doi_source="zenodo", dry_run=True)
publishing.status(task_id)
```

## How it is made

- `domain/` — `plan.py` (what each repository accepts, states, dry run), `doi.py`, `previous.py`, `versions.py` and
  `ports.py` (`PublishingService`, `PublicationFiles`, `PublishedRepositories`, `PublishingConfig`).
- `application/` — `publish.py` (the run, described at its top), `doi.py`, `session_files.py`, `previous_version.py`.
- `infrastructure/` — `publication_files.py` and `published.py`.

It uses the contracts of `hfh`, `zenodo`, `b2share`, `gbif`, `sessions`, `reports` and `products`.
