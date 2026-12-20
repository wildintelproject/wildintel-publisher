# AI Dataset examples

One folder per format a dataset in YOLO training format can come in. Everything is made up: the images are drawn
placeholders, not photographs.

| Format | How the files are laid out | Support |
|---|---|---|
| [`ultralytics/`](ultralytics/README.md) | `images/<split>` and `labels/<split>`, the most used with Ultralytics | Available |
| [`roboflow/`](roboflow/README.md) | `<split>/images` and `<split>/labels`, with `valid` for validation, as Roboflow exports it | Available: the web app arranges it |
| [`ndjson/`](ndjson/README.md) | One `.ndjson` file with the annotations and the addresses of the images | Not yet ([#130](https://github.com/wildintelproject/wildintel-publisher/issues/130)) |

The command line writes `metadata.json` in the folder it is given: work on a copy to leave an example as it is.
