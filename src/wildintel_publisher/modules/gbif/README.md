# gbif — registering a dataset

Registers or updates in GBIF's Registry a Camtrap DP package already hosted elsewhere, and writes the DOI GBIF may give it
back in the HuggingFace Hub export. Nothing is uploaded to GBIF.

## Its contract

| Contract | Operations |
|---|---|
| `GBIFService` | `connection_defaults`, `resolve_credentials`, `save_config`, `test_credentials`, `list_installations`, `search_organization_datasets`, `validate_archive`, `register`, `sync_doi`, `publish_doi_to_hfh` |

```python
gbif = wiring.build_gbif()
gbif.validate_archive(url)
gbif.register(url, output_dir, environment="sandbox", dry_run=True, ...)
```

## How it is made

- `domain/` — `registry.py` (environments, payload, checks) and `ports.py` (`GBIFService` and what it needs).
- `application/use_cases.py` — `GBIFUseCases`.
- `infrastructure/` — `registry_api.py` (`HttpGBIFRegistry`) and `files.py` (record, archive download, HuggingFace Hub).

The package inside the archive and the citation of an export are handled through ports of `products`.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
