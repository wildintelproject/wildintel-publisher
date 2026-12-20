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
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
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
def generate_metadata(
    req: GenerateMetadataRequest, sessions_service: FromDishka[SessionsService], products: FromDishka[ProductMetadataService],
    publications: FromDishka[PublicationsService],
) -> dict:
    """The "before the flow starts" step: validates the product and writes its metadata.json.

    It is needed once, as soon as a product is obtained, before any publish step or summary. With a session, its preprocessing
    phase is kept up to date.

    \f

    Args:
        req: The request.
        sessions_service: The sessions.
        products: The metadata use cases.
        publications: The record of publications.

    Returns:
        The metadata.

    Raises:
        HTTPException: 400, the product is not valid.
    """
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
        publications.link_session(req.session_task_id, req.record_id)
    if req.record_id:
        result = {**result, **_fill_as_before(req, req.record_id, result, products, publications)}
    return result


def _fill_as_before(
    req: GenerateMetadataRequest, record_id: str, metadata: dict, products: ProductMetadataService, publications: PublicationsService,
) -> dict:
    """Fills again what the user filled in of the metadata in an earlier version.

    Args:
        req: The request.
        record_id: The record.
        metadata: As just generated.
        products: The metadata use cases.
        publications: The records.

    Returns:
        The fields written; none if the record is gone.
    """
    try:
        values = publications.apply_changes(record_id, "metadata", metadata)["values"]
    except KeyError:
        return {}
    values = {key: value for key, value in values.items() if value is not None}
    if not values:
        return {}
    if req.session_task_id:
        publications.note_source_values(req.session_task_id, "metadata", {key: metadata.get(key) for key in values})
    products.update(Path(req.input_dir), values)
    return values


@router.post("/complete-metadata", response_model=MetadataAnswer, response_model_exclude_unset=True)
def complete_metadata(
    req: UpdateMetadataRequest, products: FromDishka[ProductMetadataService], publications: FromDishka[PublicationsService],
) -> dict:
    """Fills in what could not be read from the product itself.

    Only what is sent is merged into metadata.json.

    \f

    Args:
        req: The request.
        products: The metadata use cases.
        publications: The record of publications.

    Returns:
        The metadata.

    Raises:
        HTTPException: 400.
    """
    updates = req.model_dump(exclude={"input_dir", "session_task_id"}, exclude_none=True)
    try:
        if req.session_task_id:
            before = products.read(Path(req.input_dir))
            publications.note_source_values(req.session_task_id, "metadata", {key: before.get(key) for key in updates})
        return products.update(Path(req.input_dir), updates)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/datapackage-fields", response_model=DatapackageFieldsAnswer, response_model_exclude_unset=True)
def datapackage_fields(path: str, products: FromDishka[ProductMetadataService]) -> dict:
    """The main fields of datapackage.json.

    It works before metadata.json is generated, to fill in the form.

    \f

    Args:
        path: The folder of the product.
        products: The metadata use cases.

    Returns:
        The fields.
    """
    return products.read_datapackage_fields(Path(path))


@router.post("/update-datapackage", response_model=OkAnswer, response_model_exclude_unset=True)
def update_datapackage(
    req: UpdateDatapackageRequest, products: FromDishka[ProductMetadataService], publications: FromDishka[PublicationsService],
) -> dict:
    """Changes fields of datapackage.json itself.

    It is meant to be called before generating the metadata, which reads them from there.

    \f

    Args:
        req: The request.
        products: The metadata use cases.
        publications: The record of publications.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400.
    """
    updates = req.model_dump(exclude={"input_dir", "session_task_id"}, exclude_none=True)
    try:
        if req.session_task_id:
            publications.note_source_values(
                req.session_task_id, "datapackage", products.read_datapackage_fields(Path(req.input_dir)),
            )
        products.update_datapackage(Path(req.input_dir), updates)
    except (FileNotFoundError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.get("/summary", response_model=MetadataSummaryAnswer, response_model_exclude_unset=True)
def summary(path: str, products: FromDishka[ProductMetadataService]) -> dict:
    """The main fields of metadata.json.

    \f

    Args:
        path: The folder of the product.
        products: The metadata use cases.

    Returns:
        The summary.

    Raises:
        HTTPException: 404, there is no metadata.json.
    """
    try:
        return products.summary(Path(path))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/download", response_class=FileResponse, responses={200: {"content": {"application/json": {}}}})
def download(path: str, products: FromDishka[ProductMetadataService]) -> FileResponse:
    """Serves datapackage.json for download.

    \f

    Args:
        path: The folder of the product.
        products: The metadata use cases.

    Returns:
        The file.

    Raises:
        HTTPException: 404.
    """
    try:
        file_path = products.datapackage_path(Path(path))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FileResponse(file_path, filename="datapackage.json", media_type="application/json")


@router.post("/open-folder", response_model=OkAnswer, response_model_exclude_unset=True)
def open_folder(req: OpenFolderRequest, products: FromDishka[ProductMetadataService]) -> dict:
    """Opens a folder in the file manager of this machine.

    \f

    Args:
        req: The request.
        products: The metadata use cases.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 404, it is not a folder; 500, it could not be opened.
    """
    try:
        products.open_folder(Path(req.path))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        logger.warning("Could not open folder %s: %s", req.path, exc)
        raise HTTPException(500, f"Could not open the folder: {exc}") from exc
    return {"ok": True}
