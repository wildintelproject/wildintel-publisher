# updates — the version of the app

Which version runs, and whether GitHub has a newer release of the web app.

| Contract | What it is | Operations |
|---|---|---|
| `UpdatesService` | The version and the check | `current_version`, `check_for_update` |
| `Releases` | The port of where they are read | `current`, `system`, `published` |

A router asks for it as `FromDishka[UpdatesService]`.
