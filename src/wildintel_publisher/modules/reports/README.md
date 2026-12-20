# reports — what each validation and publication found and did

Kept as JSON files in the reports folder of the settings, to be read, downloaded (JSON or CSV) and removed.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `ReportsService` | The reports kept, and the making of one from what was done | `list`, `read`, `as_file`, `check`, `put`, `delete`, `delete_older_than`, `save_validation`, `save_checks`, `save_publication` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

A router asks for it as `FromDishka[ReportsService]` (`/api/reports`). From Python:

```python
reports = wiring.build_reports()
report_id = reports.save_checks(source, "yolo", structure, deep)   # None if it could not be kept
reports.list()                                                     # newest first, without their entries
body, media_type = reports.as_file(report_id, "csv")
```

A report is a by-product of something else: failing to keep one is logged, never raised, so it does not break the validation or the
publication it comes from.

## What a report holds

| Field | |
|---|---|
| `id`, `kind`, `title`, `created_at` | Which it is; `kind` is `validation` or `publication`, the time is UTC. |
| `source_dir`, `product_type`, `parameters`, `checked` | What was looked at, and how many things. |
| `checks`, `totals` | The counts of `ok`, `failed` and `warnings`, by check and in all. |
| `entries` | One for each check of one thing (the dataset or a repository): `identifier`, `check`, `status`, `message`. The CSV has these. |

Its id, and the name of its file, is `<YYYYMMDD-HHMMSS>_<kind>_<name>`.

## What it refuses

`ReportError` — a report that is not there, or an id that is not one (404 in the API); `BadFormat` — a format other than `json` or `csv` (400).

## How it is made

- `domain/` — plain Python: `report.py` (what a report is and how each kind is built) and `ports.py` (`ReportsService`, `KeptReports` and the
  errors).
- `application/use_cases.py` — `ReportsUseCases`.
- `infrastructure/` — `report_files.py` (`ReportFiles`).

What the web API answers is declared in `modules/reports/infrastructure/api_schemas.py`.

The examples of the docstrings are run by `tests/unit/reports/test_reports_examples.py`.
