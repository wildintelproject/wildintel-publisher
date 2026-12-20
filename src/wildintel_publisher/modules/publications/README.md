# publications — the record of what has been published

One JSON file per published product, in `publications/` beside the settings file, so that a new version does not start
from scratch. Unlike a session, it stays after publishing.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `PublicationsService` | The records | `list_records`, `get_record`, `check_record`, `put_record`, `note_checks`, `forget`, `note_source_values`, `link_session`, `record_publication`, `add_published`, `apply_changes`, `compare` |

Its ports are `RecordStore` (the files) and `ProductFacts` (what is read of a product).

## What a record keeps

- The **source**: its kind and what locates the product there. Never a credential.
- The **user's changes**: each field edited, with the value the source had then.
- The **options** of the preparation (coordinates, media ids).
- Each **version**: when, how much it held (counts) and what was published in each repository.

It keeps no copy of the data, so an old version cannot be rebuilt from it, and it does not notice by itself that a source
changed.

## A new version

What is published is what the source gives now with the user's changes over it. Where the source changed a field the user
had edited, the user's value is kept and the conflict is told. The counts are shown beside those of the last version;
equal counts do not mean that nothing changed.

## What is recorded

What a run releases, also when other repositories of the same run fail. A dry run records nothing. A publication only in
sandboxes is a record of its own, marked as such. Only the web app records: the command line does not.

## How it is made

- `domain/` — `record.py` (the rules) and `ports.py`.
- `application/use_cases.py` — `PublicationsUseCases`.
- `infrastructure/` — `record_files.py` (checked with Pydantic), and `product_facts.py`.

What the web API takes and answers is declared in `modules/publications/infrastructure/api_schemas.py`.
