# backup — backups of the settings and of the record of publications

A backup is a `.zip` to keep what the app knows, or to move it to another computer. It does not synchronise two
computers, nor two people.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `BackupService` | A backup made, read and restored | `create`, `read`, `restore` |

Its ports are `Archives` (the zip file) and `Kept` (one kind of what a backup holds).

## How it is used

```python
backups = wiring.build_backup()
name, data = backups.create(reports=False)
backups.read(data)                      # what it holds and what is already here; nothing is written
backups.restore(data, replace=False)    # adds what is missing
```

The web app: `GET /api/backup/download`, `POST /api/backup/read` and `POST /api/backup/restore`, the last two with the
file as the body.

## What a backup holds

`manifest.json`, `configs/<id>.json`, `publications/<id>.json` and, when asked for, `reports/<id>.json`.

It never holds passwords or tokens, the folders of this computer in the settings (reports and sessions), source images
or packages, or unfinished sessions. The records keep the path of a source that is a folder, and the reports the paths
they speak of.

## Restoring

- It adds what is not here, and replaces only when asked. A config, a record and a report are known by their id.
- The whole of it is checked before anything is written; a file with a name no backup has is refused.
- What was written is undone if it stops half way.
- A backup of a newer format is refused.
- The secrets and folders of this computer are kept; a remote of S3 keeps the keys of the one with its id.
- Source folders that are not here are listed, to be chosen again when publishing the next version.

## What it refuses

`BackupError`, whose message says why.

## How it is made

- `domain/` — `archive.py` (the format and its rules) and `ports.py`.
- `application/use_cases.py` — `BackupUseCases`.
- `infrastructure/` — `zip_files.py`, `outside.py` (over the contracts of `settings`, `publications` and `reports`).

What the web API takes and answers is declared in `modules/backup/infrastructure/api_schemas.py`.

The examples of its docstrings are run by `tests/unit/backup/test_backup_examples.py`.
