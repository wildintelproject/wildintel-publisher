# s3 — hosting a package's public images

Uploads the public images of a Camtrap DP package to a S3-compatible bucket (AWS S3, MinIO or any other) and leaves `media.csv` pointing at
them. It is not a repository of metadata but a step before publishing: it runs once on the folder of the product, before the user chooses
where to publish, so every repository later treats the images as already hosted.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `S3Service` | The saved remotes, and the upload of the public images of a package to one | `list_remotes`, `get_remote`, `test_connection`, `remote_upload_config`, `run_upload`, `start_upload`, `upload_status` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The web app (`/api/s3/…`) tries a remote, starts the upload and asks how it goes. From Python:

```python
s3 = wiring.build_s3()
s3.run_upload(input_dir=package, bucket="public", access_key=key, secret_key=secret, dry_run=True)

task_id = s3.start_upload(input_dir=package, config=s3.remote_upload_config("r1"))   # inside an event loop
s3.upload_status(task_id)
```

The status of a task:

| Field | |
|---|---|
| `status` | `running`, `done` or `error` (then `error` says why). |
| `stage` | `downloading`, `hashing`, `uploading`, `rewriting`, then `done`. |
| `log` | One entry for each file: `file`, `key` and `action` (`uploaded`, `would-upload`, `duplicate` or `failed`, whose `key` is the reason). |
| `downloaded_images`, `uploaded`, `total`, `rewritten`, `dry_run` | The counts, and whether it is a dry run. |

The tasks are kept in memory: they are gone when the app restarts.

## Where an image goes

Its key is made from the SHA-1 of its content, as git keeps its objects: `<prefix>/ab/cd/abcd…`. Equal files are stored once, and uploading
again is harmless. Its public URL is on `public_base_url` if there is one, else path-style on `endpoint_url`, else the address of AWS S3.

The keys of a bucket are looked for in what is given, then in the saved remote, then in `S3_ACCESS_KEY` and `S3_SECRET_KEY`.

## What it refuses

| Error | When |
|---|---|
| `MissingCredentials` | No access or secret key anywhere. |
| `InvalidValue` | No such remote, no bucket name, a bucket that does not exist, or no public image could be fetched. |
| `InvalidRequest` | The folder has no `media.csv`. |
| `BadCredentials` | Access to the bucket is denied. |
| `RepositoryError` | The endpoint cannot be reached or answers something unexpected. |

An image that cannot be downloaded does not stop the upload: it is logged as `failed`. An upload that fails does stop it.

## How it is made

- `domain/` — plain Python: `objects.py` (remotes, credentials, keys and public URLs) and `ports.py` (`S3Service`, `S3Config`,
  `ObjectStore`).
- `application/use_cases.py` — `S3UseCases`.
- `infrastructure/` — `boto_store.py` (`BotoStore`).

What the web API takes and answers is declared in `modules/s3/infrastructure/api_schemas.py`.

The images are handled through `PackageMedia`, a port of `products`. The wiring (`entrypoints/wiring/s3.py`) reads the remotes from the
settings.

The examples of the docstrings are run by `tests/unit/s3/test_s3_examples.py`.
