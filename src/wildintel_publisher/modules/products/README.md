# products — what is published

A Camtrap DP package, a YOLO dataset, a software repository or an AI model, with its `metadata.json`: validating it, reading and
completing its metadata, and building the export each repository uploads.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `ProductMetadataService` | The metadata of a product of any type | `product_types`, `generate`, `completeness`, `source_checks`, `run_source_checks`, `publication_checks`, `read`, `update`, `summary`, `read_datapackage_fields`, `update_datapackage`, `datapackage_path`, `open_folder` |
| `GalleryService` | A local image gallery | `resolve_source`, `read_card`, `update_card`, `read_catalog`, `update_catalog` |
| `ModelService` | A local AI model | `resolve_source`, `read_card`, `update_card` |
| `SoftwareService` | A software application given as a folder, a zip or the address of a zip | `resolve_source` |
| `YoloService` | A local YOLO dataset | `resolve_local_source`, `read_data_yaml_fields`, `update_data_yaml`, `remove_gps`, `structure_checks`, `run_deep_checks` |

Other modules build their exports through `ProductExport` and `RecordFiles`, and read packages through `PackageMedia`,
`CamtrapArchive`, `ExportCitation` and `PackageFiles` (all in `domain/ports.py`).

## How it is used

```python
products = wiring.build_product_metadata()
metadata = products.generate("camtrapdp", folder, anonymize_coordinates=True)
products.update(folder, {"title": "Lynx in Doñana"})
```

`generate` comes once, as soon as the product is obtained and before any export. What can't be read from the product is
left empty, for the user to fill in.

## The product types

Each one is a `ProductAdapter`, registered by its name:

| Type | Where its metadata comes from | What an export holds |
|---|---|---|
| `camtrapdp` | `datapackage.json` | The package without private media; in mirror mode, its images too |
| `yolo` | The extra keys of `data.yaml` | Always the whole dataset: there is no link mode |
| `software` | `CITATION.cff`, which is required | In mirror mode, the clone without `.git` |
| `ai_model` | `model.yaml` | Always `model.yaml`, `weights/` and `additional_info/`, nothing else of the folder |

The anonymizing of coordinates and the new media ids change the product itself, so every later export has them. A YOLO
dataset is never modified: only the working copy of its `data.yaml` is edited.

## What it refuses

- A product that does not validate, or an unknown type (`InvalidProduct`, `InvalidRequest`).
- Reading the metadata of a product that has none (`NotPrepared`).
- An export folder with content, unless told to overwrite it (`InvalidRequest`).
- An export beyond the limits of its repository (`LimitExceeded`).

## How it is made

- `domain/` — the pure rules (`tables.py`, `datapackage.py`, `citation.py`, `checksums.py`, `contributors.py`,
  `envelope.py`, `homepage.py`, `limits.py`, `versions.py`) and `ports.py` (the contracts and what they need).
- `application/` — `metadata.py`, `yolo.py` and `ai_model.py`.
- `infrastructure/` — `product.py` (the registry of product types and `metadata.json`), one adapter per type
  (`camtrapdp_adapter.py`, `yolo_adapter.py`, `software_adapter.py`), `common.py` (the work on files), the adapters of
  the ports.

What the web API takes and answers is declared in `modules/products/infrastructure/api_schemas.py`.

`entrypoints/wiring/products.py` registers the adapters, giving those that need something from outside: the download
workers of the settings (Camtrap DP) and git's checkout of a version (software).

The examples of its docstrings are run by `tests/unit/products/test_products_examples.py`.
