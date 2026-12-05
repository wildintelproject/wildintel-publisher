# b2share — publishing on B2SHARE (EUDAT)

Builds the record of a product, uploads it, submits it for the community's review and writes its PID or DOI back in the
Hugging Face Hub dataset.

## Its contract

| Contract | Operations |
|---|---|
| `B2ShareService` | `connection_defaults`, `resolve_token`, `save_config`, `test_token`, `search_records`, `download_draft_files`, `prepare`, `write_readme`, `upload`, `release`, `record_environment`, `cite_pid`, `sync_pid`, `publish_pid_to_hfh`, `copy_prepared_output`, `start_publish`, `publish_status` |

```python
b2share = wiring.build_b2share()
b2share.prepare(input_dir=product_dir, output_dir=record_dir, metadata=settings.B2SHARE)
b2share.upload(record_dir, token=token, environment="sandbox", community_id=community_id, hfh_repo_id=None)
b2share.release(record_dir, token=token)
```

## How it is made

- `domain/` — `record.py` (metadata, PIDs, addresses) and `ports.py` (`B2ShareService`, `B2ShareApi`, `B2ShareConfig`).
- `application/use_cases.py` — `B2ShareUseCases`.
- `infrastructure/b2share_api.py` — `HttpB2ShareApi`.

The files and documents of the product are built through `ProductExport` and `RecordFiles` of `products`, and the Hub
through `HFHService`.

A record takes at most 100 files and always goes to a community, whose moderators approve it: until then there may be no
PID. Some calls are not verified against a real upload; their comments say so.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
