"""FastAPI router — publishing a record again, step by step."""
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, BackgroundTasks, HTTPException

from wildintel_publisher.modules.flows.domain.ports import FlowsService
from wildintel_publisher.modules.flows.infrastructure.api_schemas import ConfirmFlowRequest, FlowAnswer, OpenFlowRequest
from wildintel_publisher.shared.answers import OkAnswer, TaskAnswer
from wildintel_publisher.shared.errors import AlreadyRunning, InvalidRequest, InvalidValue, MissingCredentials, NotPrepared

router = APIRouter(prefix="/api/flows", tags=["flows"], route_class=DishkaSyncRoute)


@router.post("", response_model=FlowAnswer, response_model_exclude_unset=True)
def open_flow(req: OpenFlowRequest, background: BackgroundTasks, flows: FromDishka[FlowsService]) -> dict:
    """Starts the steps before publishing a new version of a record; poll ``GET /api/flows/{flow_id}``.

    \f

    Args:
        req: The record and what was decided.
        background: Runs the steps after answering.
        flows: The flows.

    Returns:
        The flow.

    Raises:
        HTTPException: 404 no such record or flow, 400 the record cannot be repeated, 409 the flow is running.
    """
    try:
        state = flows.open(
            req.record_id, path=req.path, version=req.version, resolved=dict(req.resolved), flow_id=req.flow_id,
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0])) from exc
    except NotPrepared as exc:
        raise HTTPException(400, str(exc)) from exc
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(flows.run, state["flow_id"])
    return state


@router.get("/{flow_id}", response_model=FlowAnswer, response_model_exclude_unset=True)
def get_flow(flow_id: str, flows: FromDishka[FlowsService]) -> dict:
    """Where a flow stands.

    \f

    Args:
        flow_id: The flow.
        flows: The flows.

    Returns:
        It.

    Raises:
        HTTPException: 404.
    """
    try:
        return flows.get(flow_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0])) from exc


@router.post("/{flow_id}/confirm", response_model=TaskAnswer, response_model_exclude_unset=True)
async def confirm(flow_id: str, req: ConfirmFlowRequest, flows: FromDishka[FlowsService]) -> dict:
    """Publishes what a flow prepared; follow it with ``GET /api/publish/{task_id}``.

    \f

    Args:
        flow_id: The flow.
        req: The tokens not saved, and whether it is a dry run.
        flows: The flows.

    Returns:
        The id of the publication.

    Raises:
        HTTPException: 404, 400 it is not ready or something is missing, 409 it is publishing.
    """
    try:
        return {"task_id": flows.confirm(flow_id, tokens={str(repo): token for repo, token in req.tokens.items()}, dry_run=req.dry_run)}
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0])) from exc
    except (NotPrepared, MissingCredentials, InvalidValue, InvalidRequest) as exc:
        raise HTTPException(400, str(exc)) from exc
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc


@router.delete("/{flow_id}", response_model=OkAnswer, response_model_exclude_unset=True)
def cancel(flow_id: str, flows: FromDishka[FlowsService]) -> dict:
    """Forgets a flow that has not published.

    \f

    Args:
        flow_id: The flow.
        flows: The flows.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 409 it is running.
    """
    try:
        flows.cancel(flow_id)
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}
