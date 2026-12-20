# files — the folders and dialogs of the user's computer

The web app runs on the user's own computer: it lists folders for them, and opens the dialogs and the file manager of the
system.

| Contract | What it is | Operations |
|---|---|---|
| `FilesService` | What a router asks | `browse`, `pick_directory`, `pick_zip`, `open_directory` |
| `Desktop` | The port of the computer | `browse`, `existing_folder`, `pick_directory`, `pick_zip`, `show` |

A router asks for it as `FromDishka[FilesService]`.
