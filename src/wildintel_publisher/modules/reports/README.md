# reports — what each validation and publication found and did

Kept as JSON files in the reports folder of the settings: to be read, downloaded (JSON or CSV) and removed.

## Its contract

| Contract | Operations |
|---|---|
| `ReportsService` | `list`, `read`, `as_file`, `delete`, `delete_older_than`, `save_validation`, `save_checks`, `save_publication` |

Each operation says what it takes, gives and refuses in `domain/ports.py`.

```python
reports = wiring.build_reports()
report_id = reports.save_checks(source, "yolo", structure, deep)   # None if it could not be kept
reports.list()                                                     # newest first, without their entries
body, media_type = reports.as_file(report_id, "csv")
```

A router asks for it as `FromDishka[ReportsService]`.

## What it refuses

`ReportError` — a report that is not there, or an id that is not one; `BadFormat` — a format other than `json` or `csv`.

## How it is made

- `domain/` — `report.py` (what a report is and how each kind is built) and `ports.py` (`ReportsService`, and `KeptReports`, its port out).
- `application/use_cases.py` — `ReportsUseCases`.
- `infrastructure/report_files.py` — `ReportFiles`.
