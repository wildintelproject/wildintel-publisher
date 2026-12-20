# flows — publishing a record again

Takes the record of a published product and publishes a new version the way it was published before, step by step. For
now only AI datasets (YOLO), read from a folder, a zip file or the address of a zip.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `FlowsService` | A flow set up, run, followed, confirmed or forgotten | `open`, `run`, `get`, `confirm`, `cancel` |

## How it is used

```python
flows = wiring.build_flows()
flow_id = flows.open(record_id)["flow_id"]
flows.run(flow_id)                 # source, checks, previous, metadata, destinations
flows.get(flow_id)["ready"]
flows.confirm(flow_id)             # needs a running event loop; follow it as any publication
```

The web app: `POST /api/flows`, `GET /api/flows/{id}`, `POST /api/flows/{id}/confirm` and `DELETE /api/flows/{id}`.

## What stops a flow

The folder is not there; a check that must pass fails; the last publication cannot be found; the source changed a field
the user had edited; the version is not newer; there is no title or description; a new version cannot be made in a
repository that has an earlier one. A missing token does not stop it: it is given on confirming.

Nothing is published until `confirm`. From there it is a publication like any other: it can be followed, and resumed if
it is interrupted.

## How it is made

- `domain/` — `flow.py` (the steps and their rules) and `ports.py`.
- `application/use_cases.py` — `FlowsUseCases`, over `publications`, `products`, `publishing` and `sessions`. The state
  of a flow is kept in its session.

What the web API takes and answers is declared in `modules/flows/infrastructure/api_schemas.py`.

The examples of its docstrings are run by `tests/unit/flows/test_flows_examples.py`.
