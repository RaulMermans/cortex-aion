from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.schemas import (
    ContractCreateRequest,
    DatasetCreateRequest,
    DatasetPatchRequest,
    PreviewRequest,
    SourceCreateRequest,
    SourcePatchRequest,
    ValidateRequest,
)
from app.datasets.service import DatasetService
from app.db.session import SessionDep
from app.limits import expensive
from app.security.local_identity import LocalIdentity, resolve_local_identity
from app.workspaces.errors import WorkspaceError
from app.workspaces.service import WorkspaceService

router = APIRouter(prefix="/api/v1")


def get_identity() -> LocalIdentity:
    try:
        return resolve_local_identity(load_settings())
    except ValueError as exc:
        raise HTTPException(500, str(exc)) from None


def get_service(
    session: Session = SessionDep,
    identity: LocalIdentity = Depends(get_identity),
) -> DatasetService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    return DatasetService(session, workspaces, settings)


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


def _run_upload(file: UploadFile, service: DatasetService, fn):
    def upload():
        with expensive("upload", service.settings):
            # One byte over the limit is enough for storage to refuse it.
            return fn(file.file.read(service.settings.max_upload_bytes + 1))

    return _run(upload)


@router.get("/workspaces/{workspace_id}/sources")
def list_sources(workspace_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: {"sources": [item.model_dump(mode="json") for item in service.list_sources(workspace_id)]})


@router.post("/workspaces/{workspace_id}/sources", status_code=201)
def create_source(workspace_id: str, payload: SourceCreateRequest, service: DatasetService = Depends(get_service)):
    return _run(lambda: service.create_source(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/sources/{source_id}")
def get_source(workspace_id: str, source_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: service.get_source(workspace_id, source_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/sources/{source_id}")
def patch_source(
    workspace_id: str,
    source_id: str,
    payload: SourcePatchRequest,
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.patch_source(workspace_id, source_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/datasets")
def list_datasets(
    workspace_id: str,
    include_archived: bool = Query(default=False),
    service: DatasetService = Depends(get_service),
):
    def inner():
        datasets, stats = service.catalog(workspace_id, include_archived=include_archived)
        return {
            "datasets": [item.model_dump(mode="json") for item in datasets],
            "statistics": stats.model_dump(),
        }

    return _run(inner)


@router.post("/workspaces/{workspace_id}/datasets", status_code=201)
def create_dataset(workspace_id: str, payload: DatasetCreateRequest, service: DatasetService = Depends(get_service)):
    return _run(lambda: service.create_dataset(workspace_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/datasets/import", status_code=201)
def import_dataset(
    workspace_id: str,
    file: UploadFile = File(...),
    name: str = Form(...),
    slug: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    source_id: Optional[str] = Form(default=None),
    classification: str = Form(default="internal"),
    data_policy_acknowledged: bool = Form(default=False),
    service: DatasetService = Depends(get_service),
):
    try:
        payload = DatasetCreateRequest(
            name=name,
            slug=slug,
            description=description,
            source_id=source_id,
            classification=classification,  # type: ignore[arg-type]
            data_policy_acknowledged=data_policy_acknowledged,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(include_context=False)) from None
    return _run_upload(
        file,
        service,
        lambda content: service.import_file(
            workspace_id,
            payload=payload,
            file_bytes=content,
            filename=file.filename,
            content_type=file.content_type,
            source_id=source_id,
        ).model_dump(mode="json")
    )


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}")
def get_dataset(workspace_id: str, dataset_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: service.get_dataset(workspace_id, dataset_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/datasets/{dataset_id}")
def patch_dataset(
    workspace_id: str,
    dataset_id: str,
    payload: DatasetPatchRequest,
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.patch_dataset(workspace_id, dataset_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/archive")
def archive_dataset(workspace_id: str, dataset_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: service.archive_dataset(workspace_id, dataset_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/restore")
def restore_dataset(workspace_id: str, dataset_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: service.restore_dataset(workspace_id, dataset_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}/versions")
def list_versions(workspace_id: str, dataset_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: {"versions": [item.model_dump(mode="json") for item in service.list_versions(workspace_id, dataset_id)]})


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/versions", status_code=201)
def add_version(
    workspace_id: str,
    dataset_id: str,
    file: UploadFile = File(...),
    data_policy_acknowledged: bool = Form(default=False),
    service: DatasetService = Depends(get_service),
):
    return _run_upload(
        file,
        service,
        lambda content: service.add_version(
            workspace_id,
            dataset_id,
            file_bytes=content,
            filename=file.filename,
            content_type=file.content_type,
            data_policy_acknowledged=data_policy_acknowledged,
        ).model_dump(mode="json")
    )


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}/schema")
def get_schema(
    workspace_id: str,
    dataset_id: str,
    version_id: Optional[str] = Query(default=None),
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.schema(workspace_id, dataset_id, version_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}/versions/compare")
def compare_versions(
    workspace_id: str,
    dataset_id: str,
    left: str,
    right: str,
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.schema_diff(workspace_id, dataset_id, left, right).model_dump())


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}/profile")
def get_profile(
    workspace_id: str,
    dataset_id: str,
    version_id: Optional[str] = Query(default=None),
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.profile(workspace_id, dataset_id, version_id))


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/preview")
def preview_dataset(
    workspace_id: str,
    dataset_id: str,
    payload: PreviewRequest,
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.preview(workspace_id, dataset_id, payload))


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}/contracts")
def list_contracts(workspace_id: str, dataset_id: str, service: DatasetService = Depends(get_service)):
    return _run(lambda: {"contracts": [item.model_dump(mode="json") for item in service.list_contracts(workspace_id, dataset_id)]})


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/contracts", status_code=201)
def create_contract(
    workspace_id: str,
    dataset_id: str,
    payload: ContractCreateRequest,
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.create_contract(workspace_id, dataset_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/validate")
def validate_dataset(
    workspace_id: str,
    dataset_id: str,
    payload: ValidateRequest,
    service: DatasetService = Depends(get_service),
):
    return _run(lambda: service.validate(workspace_id, dataset_id, payload))
