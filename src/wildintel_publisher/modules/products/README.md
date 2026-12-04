# products — what is published

A product (a Camtrap DP package, a YOLO dataset, a software repository) with its `metadata.json`, whatever its type.

## Its contracts

| Contract | Operations |
|---|---|
| `ProductMetadataService` | `product_types`, `generate`, `read`, `update`, `summary`, `read_datapackage_fields`, `update_datapackage`, `datapackage_path`, `open_folder` |
| `YoloService` | `resolve_local_source`, `read_data_yaml_fields`, `update_data_yaml`, `structure_checks`, `run_deep_checks` |

Other modules build their exports through `ProductExport` and `RecordFiles`, and read packages through `PackageMedia`,
`CamtrapArchive`, `ExportCitation` and `PackageFiles` (all in `domain/ports.py`).

## How it is made

- `domain/` — the pure rules (`tables.py`, `datapackage.py`, `citation.py`, `checksums.py`, `contributors.py`,
  `envelope.py`, `homepage.py`, `limits.py`, `versions.py`) and `ports.py`.
- `application/` — `metadata.py` and `yolo.py`.
- `infrastructure/` — `product.py` (the registry of product types and `metadata.json`), one adapter per type
  (`camtrapdp_adapter.py`, `yolo_adapter.py`, `software_adapter.py`), `common.py` (the work on files) and the adapters of
  the ports.

`wiring/products.py` registers the adapters that need something from outside, giving it to them: the download workers
of the settings (Camtrap DP) and git's checkout of a version (software).

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
