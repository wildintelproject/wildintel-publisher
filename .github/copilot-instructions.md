# Instructions for Copilot code review

This repository is `wildintel-publisher`: a web app (FastAPI + React in `frontend/`) and a command line (`wpcli`) that
publish products of the WildINTEL project (Camtrap DP packages, YOLO datasets, software) to Hugging Face Hub, Zenodo,
B2SHARE and GBIF. Python 3.11+.

## Know this before you comment

- **Every product goes through the same pipeline** whatever its type or destination: metadata is generated, the files
  are prepared and validated, uploaded with a dry run first, and the media references inside the package are rewritten
  to where it ends up hosted.
- **Modules with layers.** `modules/products` has `domain`, `application` and `infrastructure`; each destination has
  its own folder in `modules/repositories`. The domain imports no adapter and no web framework. What more than one
  module needs lives in `shared`, said once.
- **Publishing is hard to undo.** A DOI or a public record cannot be taken back: a re-run after a failure must not
  create a second record, and a dry run must write nothing.
- **CI runs on every push and pull request to `main` and `development`.** The checks are
  `uv run mypy`, `uv run pytest`, the frontend (`npm run lint`, `npm test`, `npm run build`, and the generated API
  types equal to `frontend/openapi.json`) and `mkdocs build --strict`.

## What matters most in a review

1. **Credentials.** The token of a repository is sent only to that repository's host. Tokens do not reach a log, a
   report or an error message.
2. **Publishing.** A dry run writes nothing to the repository; a failure half-way is recoverable; what the repository
   answers (a DOI, a record id) is kept.
3. **Data of the user.** The files of a package are not changed in place; a file is written whole (`shared.atomic`).
4. **Paths.** A name that comes from a package, a repository or the user is not joined to a path without checking it
   stays inside the folder.
5. **The API and the frontend agree.** A change in an API schema regenerates `frontend/openapi.json` and
   `frontend/src/api.generated.ts`.
6. **A test that fails without the change.** Unit tests need no network and no account in any repository.

## Please do not

- Do not ask for a style change that the existing code does not follow.
- Do not report a problem you cannot show: give the input that makes it fail. A comment is a hypothesis that the
  author will reproduce.
- Do not suggest a new dependency for something the standard library already does.
- Do not comment on `uv.lock`, `frontend/package-lock.json`, `frontend/openapi.json` or generated files.
