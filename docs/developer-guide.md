# Developer Guide

This page is for anyone extending `wildintel-publisher` itself — adding a new product
type or a new repository integration — rather than someone just publishing a dataset.
If you only want to publish something, see the [Products](products.md) and
[Publishing Guide](publishing-guide.md) pages instead.

---

## Commit messages

Commits follow [Conventional Commits](https://www.conventionalcommits.org/): a single
type prefix, a colon, and a short imperative description.

1. Pick **one** type prefix — don't combine two:
   - `feat` — new functionality (a new command, adapter, UI feature...).
   - `fix` — a bug fix.
   - `docs` — documentation only (`docs/`, `README.md`, docstrings).
   - `chore` — maintenance with no behavior change (deps, formatting, config).
   - `ci` — GitHub Actions workflows or other CI/CD setup.
   - `refactor` — restructuring code with no behavior change.
   - `test` — adding or fixing tests only.
2. Write the summary line in the imperative mood ("add", "fix", "trigger" — not "added"/
   "fixes"/"triggered"), lower case after the colon, no trailing period, ideally under
   ~70 characters:
   ```
   ci: run docs workflow also on push to development
   ```
3. If the change needs more explanation than the summary allows, add a blank line and a
   short body explaining *why*, not what (the diff already shows what).
4. Note that `.github/workflows/docs.yml` only runs on pushes to `main`/`development`
   that touch `docs/**`, `mkdocs.yml`, or `README.md` (plus `v*.*.*` tags) — a `docs`/`ci`
   commit that doesn't touch those paths won't trigger it.

---

## Changelog

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Add an
entry under `## Upcoming release` for any user-facing change (new feature, bug fix,
behavior change) as part of the same commit/PR that makes the change — not as a separate
step afterwards.

- The CLI and the web app are tagged and released independently (`vX.Y.Z` vs.
  `web-vX.Y.Z`), so once a release is cut, its entries move from `## Upcoming release`
  into a dated section headed `### [CLI vX.Y.Z](...)` or `### [Web vX.Y.Z](...)` — see the
  existing entries for the exact link format.
- `.github/workflows/release-cli.yml` and `release-web.yml` read straight from
  `CHANGELOG.md` (via `awk`) to populate GitHub Release notes: the stable-release step
  matches the `### [CLI vX.Y.Z]`/`### [Web vX.Y.Z]` header for the tag being released, and
  the dev-build step matches `## Upcoming release`. A change that isn't logged in the
  changelog won't show up in the release notes, even if it's in the diff.

---

## Project layout

```
src/wildintel_publisher/
├── modules/                 ← what the app does, one folder per concern
│   ├── reports/             ← domain/ · application/ · infrastructure/
│   ├── products/            ← product types and their adapters (Camtrap DP, YOLO, software)
│   ├── sources/             ← where products come from: TRAPPER, archives, git
│   ├── repositories/        ← where a product is published: hfh/ zenodo/ b2share/ gbif/, a module each
│   ├── s3/                  ← the public images in S3-compatible storage
│   ├── publishing/          ← multi-repository sequencing, DOIs, previous versions
│   ├── sessions/            ← the wizard's sessions (domain/ · application/ · infrastructure/)
│   └── settings/            ← settings.toml (Dynaconf + Pydantic; domain/ · application/ · infrastructure/)
├── shared/                  ← the app's folders, logging, the system's folder dialog, safe zip extraction
├── entrypoints/
│   ├── api/                 ← FastAPI routers and request models
│   ├── cli/                 ← the command-line app (Typer): app.py and its commands
│   └── wiring/              ← where the modules are put together (Dishka)
│   ├── config.py            ← the settings, for the entry points
├── web/                     ← the FastAPI app, the executable's entry point, server settings
└── wpcli.py                 ← project management (`wpcli`): dev, tests, docs, packages

frontend/src/                ← the web app's wizard UI (React + Vite)
templates/                   ← Jinja templates for the READMEs / CITATION.cff / LICENSE
tests/                       ← unit/, integration/ (CLI), web/ (backend)
```

The CLI and the web app drive the same modules: a product type or repository integration written in a module is available
to both, and the web side only adds a router, a request model and a UI form.

---

## Architecture

The package is organised as a **hexagonal architecture** (ports and adapters), the one of
[wildintel-uploader](https://github.com/wildintelproject/wildintel-uploader). Each module has up to three layers, and
**a layer only looks inwards**:

- `domain/` — plain Python: its rules, its contract (`ReportsService`) and its ports out (`ports.py`).
- `application/` — the use cases: the contract implemented over the ports.
- `infrastructure/` — the adapters: files, remote services, the models of its web API.

A module uses another only through its domain. `entrypoints/wiring/` is the one place that chooses each adapter and gives
the contracts to the entry points (Dishka: `FromDishka[ReportsService]` in a router).

Every module is separated this way. `tests/unit/app/test_architecture.py` holds the rules between layers and between
modules: no two may reach each other in a ring (the versions of a product are compared in
`products/domain/versions.py`, so that no repository depends on `publishing`). `tests/unit/app/test_ports.py` holds that
every port is implemented, that no adapter is left abstract and that each one takes what its port says.

**Errors.** What the app refuses or cannot do is raised as one of the classes of `shared/errors.py`, with a message for
the person. A router raises an `HTTPException` *from* it, and `entrypoints/api/problems.py` answers it as a problem
detail (see [API errors](errors.md)); a new class needs its kind there and its entry in that page.

**The modules.** Each one says what it does, its contract and how it is used in a README beside it:

| Module | What it is |
|---|---|
| [`sources`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/sources/README.md) | Where products come from: TRAPPER, Agouti, archives, folders, git |
| [`products`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/products/README.md) | Product types, their metadata and their exports |
| [`files`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/files/README.md) | The folders and dialogs of the user's computer |
| [`updates`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/updates/README.md) | The version of the app, and whether there is a newer one |
| [`backup`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/backup/README.md) | Backups of the settings and of the record of publications |
| [`flows`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/flows/README.md) | Publishing a record again, step by step |
| [`publications`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/publications/README.md) | The record of what has been published |
| [`repositories/hfh`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/repositories/hfh/README.md) | Hugging Face Hub |
| [`repositories/zenodo`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/repositories/zenodo/README.md) | Zenodo |
| [`repositories/b2share`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/repositories/b2share/README.md) | B2SHARE |
| [`repositories/gbif`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/repositories/gbif/README.md) | GBIF |
| [`s3`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/s3/README.md) | The public images in S3-compatible storage |
| [`publishing`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/publishing/README.md) | Publishing to several repositories |
| [`sessions`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/sessions/README.md) | The sessions of the wizard |
| [`reports`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/reports/README.md) | The reports kept of each run |
| [`settings`](https://github.com/wildintelproject/wildintel-publisher/blob/development/src/wildintel_publisher/modules/settings/README.md) | settings.toml |

`tests/unit/app/test_module_docs.py` fails for a module with no README, for an operation of its contract the README does
not name, and for a README this table does not link.

---

## Docstrings

The convention is that of [wildintel-uploader](https://github.com/wildintelproject/wildintel-uploader), in English:

- Every function and class says what it does in its first line, then `Args:`, `Returns:`, `Raises:` and `Examples:`
  (Google style), without the types the annotations already say.
- A contract is documented whole in its `domain/ports.py`. What implements it says ``See ``Port.method``.`` and only what
  it adds.
- A route of the web API and a command keep their first lines for the person, as the OpenAPI and the help of the command
  show them. What is only for the code goes after a form feed (`\f`). The options of a command are told in their `help=`.
- The examples of plain Python are doctests (`>>>`) and they are run: `tests/unit/<module>/test_<module>_examples.py`,
  `tests/unit/shared/test_shared_examples.py` for `shared/` and `tests/unit/app/test_entrypoints_examples.py` for the entry
  points. A new module with examples is added to the list of its test. What touches the disk or a service has an
  `Example::` block, which is only read.
- In `domain/` and `application/`, `tests/unit/app/test_architecture.py` reads the docstrings too: do not name there what
  does input or output (`httpx.`, `os.`, `open(`…).

After changing the docstring of a route or of an answer, make the OpenAPI and the frontend's types again (see
[The types of the API's answers](#the-types-of-the-apis-answers)).

---

## Running the web app locally

From the repository's root (requires Node.js v18+ for the frontend):

```bash
uv sync --group dev
uv run wpcli dev
```

This starts the FastAPI backend (`--reload`, default port `8767` or
`WILDINTEL_PUBLISHER_WEB_PORT`) and the Vite frontend dev server (port `5174`) together,
streaming both logs interleaved — Ctrl+C stops both. Override ports with
`--backend-port`/`--frontend-port`.

`wpcli` (`src/wildintel_publisher/wpcli.py`) manages the whole project, and also exposes
each piece individually, useful when you only need one side running:

| Command | Does |
|---|---|
| `uv run wpcli backend serve [dev\|prod\|debug]` | Backend only — `dev` reloads on change, `prod` runs multi-worker without reload, `debug` waits for a debugger on port 5678. |
| `uv run wpcli test [unit\|integration\|web\|all]` | Python test suites (`-v`/`-k` passthrough). `backend test` runs them all. |
| `uv run wpcli frontend dev` | Frontend dev server only (hot-reload). |
| `uv run wpcli frontend build` | Production build → `frontend/dist/`. |
| `uv run wpcli frontend preview` | Serves the production build locally. |
| `uv run wpcli frontend lint` | oxlint over the frontend source. |
| `uv run wpcli frontend test` | Frontend Vitest suite. |
| `uv run wpcli docs serve\|build\|pdf\|screenshots` | These docs: serve them, build the site or a single PDF, regenerate the web manual's screenshots. |
| `npm run screenshots:yolo` / `npm run screenshots:model` / `npm run screenshots:gallery` (in `frontend/`) | Regenerate the screenshots of the AI Dataset, the AI Model or the Image Gallery walkthrough. Unlike the one above, it starts the real backend with a throwaway home folder (made-up tokens, nothing is sent) and drives the real wizard; it needs the built frontend (`npm run build`), Playwright and Chrome. |
| `uv run wpcli dump-source [-o source.txt] [--split] [--max-kb 500]` | The app's source (`src/wildintel_publisher`) in a text file; with `--split`, in parts of at most `--max-kb` named `source-001.txt`, `source-002.txt`… |
| `uv run wpcli package build` | The executable for this system (AppImage / `.exe` / `.dmg`) in `dist/` — one binary: no arguments starts the web app, any runs the CLI. |

This `dev` command is for local development only — end users run the app from the
prebuilt release binary instead (see the
[Web App User Guide's "Getting the web app"](guide-web.md#getting-the-web-app)).

---

## Adding a new product type

A **product type** (`camtrapdp`, `yolo`, `software`) is a kind of thing `wildintel-publisher` can turn into a publishable
export. After the product is obtained, the later steps read the generic `metadata.json` and ask the type's adapter for
what is particular to its files.

### 1. Name the type

Add its constant to `modules/products/domain/envelope.py`, beside `CAMTRAPDP`, `YOLO` and `SOFTWARE`.

### 2. Implement the `ProductAdapter` port

`ProductAdapter` is an abstract class in `modules/products/domain/ports.py`; its docstrings are the contract of each
method. Write one subclass per type in `modules/products/infrastructure/`, as `camtrapdp_adapter.py`,
`yolo_adapter.py` and `software_adapter.py` do. It declares two attributes, `product_type` and `always_mirror` (true when
mirror and link cannot mean anything different), and every method:

| Method | Responsibility |
|---|---|
| `validate` | Refuse a folder that is not a product of this type (`InvalidProduct`). |
| `extract_metadata` | Read title, description, version, license, authors and homepage. What is optional and cannot be determined is left empty, and the user is asked for it. |
| `checkout_release` | Move a git checkout to the tag of its version; nothing to do for other products. |
| `prepare` | Copy or generate the product's own files in the folder of an export. |
| `anonymize_coordinates`, `randomize_media_ids` | Change the product itself, for the types that have coordinates or media ids. |
| `extract_core_files` | Copy only the product's own files out of an export, to chain one repository into the next. |
| `link_media_to_hfh` | Point the media references to a Hugging Face dataset; `0` if there are none. |
| `bundle_local_zip` | Write one zip of the product, for the repositories that do not host folders. |
| `readme_context` | The template variables particular to this type; `{}` if none. |

### 3. Register it

In `entrypoints/wiring/products.py`, giving it what it needs from the settings or from another module:

```python
product.register_adapter(MyNewAdapter())
```

`tests/unit/app/test_ports.py` fails if a method is missing or does not take what the port says.

### 4. Teach what depends on the type

Registering the adapter is not enough. Check each of these:

- `modules/publishing/domain/plan.py` — which repositories accept the type (`ALLOWED_REPOS_BY_PRODUCT_TYPE`) and which
  DOI is the main one by default.
- The use cases of `modules/repositories/hfh`, `zenodo` and `b2share`, which treat Camtrap DP and YOLO apart in places,
  and `publishing/application/configuration.py`.
- A source that obtains it, in `modules/sources/`, if the existing ones cannot.
- The web app: `frontend/src/types.ts`, `productFiles.ts`, `pages/WizardPage.tsx` and the publish forms.
- The templates in `templates/`.

### 5. Write the docs and tests

- A `docs/product-<name>.md` page (see `product-camtrapdp.md` or `product-yolo.md`: what it is, its raw layout, turning
  it into a publishable product, publishing it), linked from the table of `docs/products.md` and the nav of `mkdocs.yml`.
- `tests/unit/test_<name>_adapter.py`, as `test_camtrapdp_adapter.py` and `test_yolo_adapter.py`.

---

## Adding a new repository integration

A **repository integration** (`modules/repositories/hfh`, `modules/repositories/zenodo`, `modules/repositories/b2share`) is one module per external service, in
`modules/repositories/`: a folder that only groups them, so each one is still a module of its own.
Each has its contract (`HFHService`, `ZenodoService`, `B2ShareService`) with the same shape of steps — `prepare`,
`upload`, `release` — so the CLI and the publication to several repositories drive them alike.

### Conventions every repository module follows

- **`prepare(...)`** — builds the product's files and the repository's own `README.md`/`CITATION.cff`/`LICENSE`/
  `checksums-sha256.txt`, all through `ProductExport` of `products`.
- **`upload(output_dir, *, token, ...)`** — creates the remote repository, draft or deposition if there is none, uploads
  the files and writes a record file (`RECORD_FILENAME`, e.g. `zenodo_record.json`) in `output_dir`, so that a later step
  finds the remote id. Calling it again must reuse what is there.
- **`release(...)`** — the "lock" step; see [Locking a publish](publishing-guide.md#locking-a-publish) for how
  differently this behaves per repository.

### DOI capability: `PROVIDES_DOI`

The domain of each module declares `PROVIDES_DOI`: `True` for Zenodo and B2SHARE (they mint a DOI/PID), `False` for
Hugging Face Hub. If your repository does:

1. Set `PROVIDES_DOI = True`.
2. Reserve the DOI as early as possible, before uploading any file, and write it in `CITATION.cff` with
   `ProductExport.add_identifier`. That is what lets `PublishingService.populate` run once, after every repository has
   uploaded, with every DOI known.
3. Write the id in your record file, and teach `modules/publishing/domain/doi.py` to read it (`REPO_RULES`,
   `REPO_LABELS`, `identifier_of`).
4. Optionally leave a placeholder in the README while there is no DOI.

If it does not, `populate` only writes the others' DOIs into your `CITATION.cff`, one of them as primary (by default
Zenodo's, else B2SHARE's; see `default_primary_doi_source`; the wizard asks only for Camtrap DP).

### `common.py` helpers to reuse rather than reimplement

- `render_text_template` — Jinja2 rendering used by every repository's own
  `write_readme`, merging the generic context with the product adapter's own
  `readme_context()`.
- `write_citation` — writes `CITATION.cff` from a shared template.
- `patch_citation_with_identifier(citation_path, *, value, kind, url, description, allow_as_primary)` —
  the single primitive behind every DOI/PID patch: writes to `CITATION.cff`'s top-level
  `doi`/`url` fields when allowed and appropriate, otherwise appends/replaces an entry in
  its `identifiers` list. Returns whether the file actually changed, so callers know
  whether to regenerate checksums and re-upload.
- `write_checksums` — regenerates `checksums-sha256.txt` for a whole `output_dir`; call
  this any time a later step patches a file that's already been checksummed.
- `zip_directory` / `write_local_zip` — generic zip bundling for self-contained exports.

### Wiring it up

- **Module**: `modules/repositories/<repo>/` with `domain/` (rules and `ports.py`), `application/` (use cases), `infrastructure/`
  (the adapter of its API) and a README listing the contract's operations; follow `modules/repositories/zenodo`.
- **Wiring**: `entrypoints/wiring/<repo>.py`, added to the container.
- **CLI**: `entrypoints/cli/<repo>.py`, registered in `entrypoints/cli/app.py`.
- **Web app**: `entrypoints/api/<repo>.py`; add the repository to the steps of
  `modules/publishing/application/repositories.py` (its steps), to `publish.py` and to `domain/plan.py`, to `RepoPublishConfig` in
  `modules/publishing/infrastructure/api_schemas.py`, and a form on the frontend (see `ZenodoPublishForm.tsx`).

### Write the docs and tests

- A `docs/publishing-<repo>.md` page (see the existing three for the expected shape:
  what gets uploaded, prepare/upload/release commands for every product type, locking
  semantics), linked from `publishing-guide.md`'s repository table and `mkdocs.yml`'s
  nav.
- Unit tests mocking the repository's HTTP API (see `tests/unit/test_zenodo_service.py`/
  `test_b2share_service.py`), plus integration-style CLI tests (see
  `tests/integration/test_hfh_cli.py`).

## The types of the API's answers

A route declares what it answers (`response_model=XAnswer, response_model_exclude_unset=True`), with the schema in
`modules/<m>/infrastructure/api_schemas.py` of its module (`entrypoints/api/api_schemas.py` for the routes of no module). The schema is an
`ExactAnswer` (a key it does not say is refused) or an `Answer` (passed on), from `shared/answers.py`. A test fails for a
route that declares none and does not answer a file.

After changing one, make the OpenAPI and the frontend's types again; a test and the CI fail if they are out of date:

```bash
uv run python -m wildintel_publisher.web.openapi
cd frontend && npm run api:types
```

`frontend/src/api.contract.ts` holds the types written by hand to those of the OpenAPI: one line for each function of `api.ts`, which
stops compiling (`npm run build`) when what its route answers no longer fits what it says it returns. What it does not check, and why,
is written at its top. A new function of `api.ts` gets its line there.

