# End-to-end tests of publishing a YOLO dataset

They publish a tiny, made-up dataset to the **test environments** and download it again. They are not part of the suite:
`pytest` does not collect this folder unless it is named.

```bash
WILDINTEL_E2E=1 uv run pytest tests/e2e -v                              # dry runs and drafts
WILDINTEL_E2E=1 WILDINTEL_E2E_PUBLISH=1 uv run pytest tests/e2e -v      # also publishes
```

| Variable | For |
|---|---|
| `WILDINTEL_E2E` | Runs the folder. Dry runs need nothing else |
| `WILDINTEL_E2E_PUBLISH` | Publishes in the test environments. **Zenodo sandbox and B2SHARE training records cannot be deleted** |
| `WILDINTEL_E2E_ALL_ORDERS` | Every order of the repositories (15) instead of one per combination (7) |
| `WILDINTEL_E2E_HF_TOKEN`, `WILDINTEL_E2E_HF_NAMESPACE` | A write token and the user or organisation. Repositories are private and deleted after |
| `WILDINTEL_E2E_ZENODO_TOKEN` | A token of sandbox.zenodo.org with `deposit:write` and `deposit:actions` |
| `WILDINTEL_E2E_B2SHARE_TOKEN`, `WILDINTEL_E2E_B2SHARE_COMMUNITY` | A token of trng-b2share.eudat.eu and the id of a community |

A test is skipped when a credential it needs is missing. The app keeps what it is given in a temporary home, removed at
the end. Never point these variables at production tokens. GBIF does not take YOLO datasets, so it is not here.

| File | What it covers |
|---|---|
| `test_dry_run.py` | Every combination, without network or credentials |
| `test_drafts.py` | Each record repository: prepare, upload a draft, download, delete |
| `test_publish.py` | Every combination: version 1.0, then a new version 1.1 of it; a zip as source; resume after a failure |
