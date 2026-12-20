# gbif — registering a dataset

Registers or updates in GBIF's Registry a Camtrap DP package already hosted elsewhere, and writes the DOI GBIF may give it back in the Hugging
Face Hub export. **Nothing is uploaded to GBIF**: the dataset gets a `CAMTRAP_DP` endpoint, the address GBIF's crawler fetches the package
from. It takes an organization and an installation registered and endorsed by hand on gbif.org (or its sandbox, gbif-test.org).

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `GBIFService` | The connection, the check of an archive, the registration and its DOI | `connection_defaults`, `resolve_credentials`, `save_config`, `test_credentials`, `list_installations`, `search_organization_datasets`, `validate_archive`, `register`, `sync_doi`, `publish_doi_to_hfh` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The web app (`/api/gbif/…`) and the command line (`gbif …`) use it. From Python:

```python
gbif = wiring.build_gbif()
gbif.validate_archive(url)
gbif.register(url, output_dir, dry_run=True, environment="sandbox", ...)
```

The dataset a registration updates is the `dataset_key` given, else the one remembered in `output_dir`
(`gbif_linked_dataset_record.json`), else a new one. The credentials are those given, else `GBIF_USERNAME` and `GBIF_PASSWORD`, else the
saved ones of the environment.

## What the archive must be

A zip with a valid Camtrap DP whose `media.csv` has a public http(s) address in every `filePath`. GBIF never hosts the media, and its crawler
gives up on anything else without saying why: `validate_archive` says it beforehand.

## What it refuses

| Error | When |
|---|---|
| `MissingCredentials`, `NotConfigured` | Credentials or keys are missing. |
| `BadCredentials` | GBIF rejects the credentials. |
| `InvalidRequest` | The address or the environment is not valid. |
| `SourceError`, `InvalidProduct` | The archive cannot be downloaded, or is not what GBIF can crawl. |
| `NotPrepared` | There is no DOI to sync, or no export to write it in. |
| `RepositoryError` | The Registry answers with an error. |

## How it is made

- `domain/` — plain Python: `registry.py` (environments, payload, checks) and `ports.py` (`GBIFService` and what it needs).
- `application/use_cases.py` — `GBIFUseCases`.
- `infrastructure/` — `registry_api.py` (`HttpGBIFRegistry`), `files.py` (the record, the download of an archive, Hugging Face Hub).

What the web API takes and answers is declared in `modules/repositories/gbif/infrastructure/api_schemas.py`.

The package inside the archive and the citation of an export are handled through ports of `products`.

The examples of the docstrings are run by `tests/unit/gbif/test_gbif_examples.py`.
