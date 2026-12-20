# settings — settings.toml and its configs

The app's settings, in TOML files in the user's app folder and not in the repository, as the credentials belong to each
computer: the default one, any extra config, and which one is in use.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `SettingsService` | The settings and their configs | `load`, `save`, `replace`, `public`, `set_show_welcome`, `secret_fields`, `active_config_id`, `active_config_file`, `list_configs`, `create_config`, `set_active_config`, `config_file_for`, `saved_config_file`, `reports_dir`, `sessions_dir`, `log_snapshot`, `clear_log`, `apply_log_level` |
| `SettingsFiles` | The port of the files | `path`, `exists`, `extra_ids`, `chosen_id`, `choose`, `read`, `write`, `dump`, `defaults`, `secret_fields` |
| `AppLog` | The port of the app's log | `snapshot`, `clear`, `apply_level` |

## How it is used

```python
service = wiring.build_settings()
settings = service.load()              # the active config's
service.create_config("My project")    # "my-project", not made active
```

A router asks for it as `FromDishka[SettingsService]`; the command line uses the functions of `entrypoints/config.py`.

## Secrets

A new setting is a field of its section in `schema.py`, with its description; a secret is marked
`json_schema_extra={"secret": True}` and `repr=False`. The web app never gets the value of a secret, only whether it is
saved, and saving one left blank keeps the saved one. The download of a config is the exception: it is the file itself.

## What it refuses

- A config whose name has no letters or digits (`InvalidValue`).
- A config that does not exist (`KeyError`).
- A folder of reports or sessions that is not absolute, and any value that does not match the schema.

## How it is made

- `domain/` — `rules.py` (naming a config, blank secrets, reading a file of an older version), `models.py` and `ports.py`.
- `application/use_cases.py` — `SettingsUseCases`.
- `infrastructure/` — `schema.py` (the shape of the file, validated with Pydantic), `toml_files.py` (`TomlSettingsFiles`,
  read with Dynaconf, so the `WILDINTEL_PUBLISHER_*` variables take priority).

What the web API takes and answers is declared in `modules/settings/infrastructure/api_schemas.py`.

The examples of its docstrings are run by `tests/unit/settings/test_settings_examples.py`.
