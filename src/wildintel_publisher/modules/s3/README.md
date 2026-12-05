# s3 — hosting a package's public images

Uploads the public images of a Camtrap DP package to a S3-compatible bucket and leaves `media.csv` pointing at them.

## Its contract

| Contract | Operations |
|---|---|
| `S3Service` | `list_remotes`, `get_remote`, `test_connection`, `remote_upload_config`, `run_upload`, `start_upload`, `upload_status` |

```python
s3 = wiring.build_s3()
s3.run_upload(input_dir=package, bucket="public", access_key=key, secret_key=secret, dry_run=True)
```

## How it is made

- `domain/` — `objects.py` (remotes, credentials, keys and public URLs) and `ports.py` (`S3Service`, `S3Config`, `ObjectStore`).
- `application/use_cases.py` — `S3UseCases`.
- `infrastructure/boto_store.py` — `BotoStore`.

The images are handled through `PackageMedia`, a port of `products`. The wiring reads the remotes from the settings.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
