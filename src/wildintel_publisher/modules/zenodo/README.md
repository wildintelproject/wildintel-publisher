# zenodo — publishing on Zenodo

Builds the record of a product, uploads it, publishes it (a permanent DOI) and writes the DOI back in the Hugging Face Hub
dataset.

## Its contract

| Contract | Operations |
|---|---|
| `ZenodoService` | `connection_defaults`, `resolve_token`, `save_config`, `test_token`, `search_depositions`, `download_files`, `prepare`, `write_readme`, `upload`, `release`, `record_environment`, `cite_doi`, `sync_doi`, `publish_doi_to_hfh`, `copy_prepared_output`, `start_publish`, `publish_status` |

```python
zenodo = wiring.build_zenodo()
zenodo.prepare(input_dir=product_dir, output_dir=record_dir, metadata=settings.ZENODO)
zenodo.upload(record_dir, token=token, environment="sandbox", communities=None, hfh_repo_id=None)
zenodo.release(record_dir, token=token)
```

## How it is made

- `domain/` — `deposit.py` (metadata, states, addresses) and `ports.py` (`ZenodoService`, `ZenodoApi`, `ZenodoConfig`).
- `application/use_cases.py` — `ZenodoUseCases`.
- `infrastructure/` — `zenodo_api.py` (`HttpZenodoApi`).

The files and documents of the product are built through `ProductExport` and `RecordFiles` of `products`, and the Hub through `HFHService`.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
