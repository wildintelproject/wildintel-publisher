# hfh — publishing on Hugging Face Hub

Builds the export of a product as a dataset repository, uploads it, tags the version and makes it public; later writes in it
the DOI or PID other repositories gave the dataset.

## Its contract

| Contract | Operations |
|---|---|
| `HFHService` | `connection_defaults`, `resolve_token`, `save_config`, `test_token`, `repo_exists`, `list_my_datasets`, `tag_exists`, `prepare`, `write_readme`, `upload`, `tag_release`, `release`, `copy_prepared_output`, `download_repo`, `sync_in_repo`, `start_publish`, `publish_status` |

```python
hfh = wiring.build_hfh()
hfh.prepare(input_dir=product_dir, output_dir=export_dir, metadata=settings.HFH)
hfh.upload(export_dir, repo_id="org/dataset", token=token)
hfh.tag_release(repo_id="org/dataset", token=token, version="1.0")
```

## How it is made

- `domain/` — `repository.py` (what the repository holds) and `ports.py` (`HFHService`, `Hub`, `ExportFiles`, `HFHConfig`).
- `application/use_cases.py` — `HFHUseCases`.
- `infrastructure/` — `hub.py` (`HuggingFaceHub`) and `export_files.py` (`DiskExportFiles`).

The product's files and documents are built through `ProductExport` of `products`.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
