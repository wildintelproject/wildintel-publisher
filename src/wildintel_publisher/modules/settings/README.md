# settings — settings.toml and its configs

The app's settings, in TOML files in the user's app folder: the default one, any extra config, and which one is in use.

## Its contract

| Contract | Operations |
|---|---|
| `SettingsService` | `load`, `save`, `replace`, `secret_fields`, `active_config_id`, `active_config_file`, `list_configs`, `create_config`, `set_active_config`, `config_file_for`, `saved_config_file`, `reports_dir`, `sessions_dir` |

```python
service = wiring.build_settings()
settings = service.load()              # the active config's
service.create_config("My project")    # "my-project", not made active
```

A router asks for it as `FromDishka[SettingsService]`; the command line uses the functions of `entrypoints/config.py`.

## How it is made

- `domain/` — `rules.py` (naming a config, blank secrets, reading a file of an older version), `models.py` and `ports.py`
  (`SettingsService`, `SettingsFiles`).
- `application/use_cases.py` — `SettingsUseCases`.
- `infrastructure/` — `schema.py` (the shape of the file, validated with Pydantic) and `toml_files.py` (`TomlSettingsFiles`).

A new setting is a field of its section in `schema.py`, with its description; a secret is marked
`json_schema_extra={"secret": True}`.

What the API takes for this module is declared in `infrastructure/api_schemas.py`.
