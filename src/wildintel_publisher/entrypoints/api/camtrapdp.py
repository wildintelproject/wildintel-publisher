"""FastAPI router — reading/serving an already-obtained product directory
(Camtrap DP, a YOLO dataset...; regardless of source: Trapper today, a local
directory picked by the user)."""
import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    GenerateMetadataRequest,
    OpenFolderRequest,
    UpdateDatapackageRequest,
    UpdateMetadataRequest,
)
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    DatapackageFieldsAnswer,
    MetadataAnswer,
    MetadataSummaryAnswer,
)
from wildintel_publisher.shared.answers import (
    OkAnswer,
)

router = APIRouter(prefix="/api/camtrapdp", tags=["camtrapdp"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.post("/generate-metadata", response_model=MetadataAnswer, response_model_exclude_unset=True)
def generate_metadata(req: GenerateMetadataRequest, sessions_service: FromDishka[SessionsService], products: FromDishka[ProductMetadataService]) -> dict:
    """The "before the flow starts" step: validates the product and writes
    metadata.json into req.input_dir (see
    ProductMetadataService.generate) — required once, right after a
    product is obtained (download finishes, or a local directory is picked),
    before any publish step or /summary call can use it.

    req.session_task_id (absent for a Local Directory source, or any
    request that predates this feature) flips that session's own phase to
    "preprocessing"/"preprocessed" on the way in/out — a no-op if no session
    with that task_id exists on disk (see session_store.write_preprocessing_phase)."""
    choices = {
        "anonymize_coordinates": req.anonymize_coordinates, "coordinate_decimals": req.coordinate_decimals,
        "randomize_media_ids": req.randomize_media_ids, "media_id_domain": req.media_id_domain,
    }
    try:
        result = products.generate(
            req.product_type, Path(req.input_dir),
            anonymize_coordinates=req.anonymize_coordinates, coordinate_decimals=req.coordinate_decimals,
            randomize_media_ids=req.randomize_media_ids, media_id_domain=req.media_id_domain,
        )
    except RuntimeError as exc:
        if req.session_task_id:
            sessions_service.write_preprocessing_phase(req.session_task_id, status="error", error=str(exc), choices=choices)
        raise HTTPException(400, str(exc)) from exc
    if req.session_task_id:
        sessions_service.write_preprocessing_phase(req.session_task_id, status="done", error=None, choices=choices)
    return result


@router.post("/complete-metadata", response_model=MetadataAnswer, response_model_exclude_unset=True)
def complete_metadata(req: UpdateMetadataRequest, products: FromDishka[ProductMetadataService]) -> dict:
    """Fills in whatever generate-metadata's best-effort extraction
    couldn't determine from the product itself (see
    missing_required_fields) — the wizard calls this once
    the user has supplied the missing fields, merging only what's actually
    provided into the existing metadata.json."""
    updates = req.model_dump(exclude={"input_dir"}, exclude_none=True)
    try:
        return products.update(Path(req.input_dir), updates)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/datapackage-fields", response_model=DatapackageFieldsAnswer, response_model_exclude_unset=True)
def datapackage_fields(path: str, products: FromDishka[ProductMetadataService]) -> dict:
    """name/title/description/version/homepage/contributors straight from
    <path>/datapackage.json itself — unlike /summary above, works even
    before generate-metadata has ever run (no metadata.json needed), so the
    wizard's metadata-editing step can pre-fill its form right after the
    source is downloaded/resolved."""
    return products.read_datapackage_fields(Path(path))


@router.post("/update-datapackage", response_model=OkAnswer, response_model_exclude_unset=True)
def update_datapackage(req: UpdateDatapackageRequest, products: FromDishka[ProductMetadataService]) -> dict:
    """Patches <req.input_dir>/datapackage.json itself (not metadata.json —
    see /complete-metadata above) with whatever fields are provided. Meant
    to be called BEFORE /generate-metadata (see
    services.common.update_datapackage_fields's docstring for why that
    ordering is enough to sync metadata.json for free)."""
    updates = req.model_dump(exclude={"input_dir"}, exclude_none=True)
    try:
        products.update_datapackage(Path(req.input_dir), updates)
    except (FileNotFoundError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.get("/summary", response_model=MetadataSummaryAnswer, response_model_exclude_unset=True)
def summary(path: str, products: FromDishka[ProductMetadataService]) -> dict:
    """Title/description/version/license/authors/homepage/product_type from
    <path>/metadata.json (see generate_metadata)."""
    try:
        return products.summary(Path(path))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/download")
def download(path: str, products: FromDishka[ProductMetadataService]) -> FileResponse:
    """Serves <path>/datapackage.json for download."""
    try:
        file_path = products.datapackage_path(Path(path))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FileResponse(file_path, filename="datapackage.json", media_type="application/json")


@router.post("/open-folder", response_model=OkAnswer, response_model_exclude_unset=True)
def open_folder(req: OpenFolderRequest, products: FromDishka[ProductMetadataService]) -> dict:
    """Opens <path> in the OS's native file manager."""
    try:
        products.open_folder(Path(req.path))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        logger.warning("Could not open folder %s: %s", req.path, exc)
        raise HTTPException(500, f"Could not open the folder: {exc}") from exc
    return {"ok": True}
