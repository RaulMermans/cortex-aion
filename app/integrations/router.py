from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.integrations.schemas import ConnectionPatchRequest, ConnectionWriteRequest, RegisterAssetRequest
from app.integrations.service import IntegrationService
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
    session: Session = Depends(session_dependency),
    identity: LocalIdentity = Depends(get_identity),
) -> IntegrationService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    return IntegrationService(session, workspaces, datasets, settings)


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


@router.get("/integrations/bindings")
def list_bindings(service: IntegrationService = Depends(get_service)):
    return _run(lambda: {"bindings": [item.model_dump(mode="json") for item in service.list_bindings()]})


@router.get("/workspaces/{workspace_id}/connections")
def list_connections(
    workspace_id: str,
    q: str = "",
    provider: str = "",
    status: str = "",
    service: IntegrationService = Depends(get_service),
):
    return _run(
        lambda: {
            "connections": [
                item.model_dump(mode="json") for item in service.list_connections(workspace_id, q=q, provider=provider, status=status)
            ]
        }
    )


@router.post("/workspaces/{workspace_id}/connections", status_code=201)
def create_connection(workspace_id: str, payload: ConnectionWriteRequest, service: IntegrationService = Depends(get_service)):
    return _run(lambda: service.create_connection(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/connections/{connection_id}")
def get_connection(workspace_id: str, connection_id: str, service: IntegrationService = Depends(get_service)):
    return _run(lambda: service.get_connection(workspace_id, connection_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/connections/{connection_id}")
def patch_connection(
    workspace_id: str,
    connection_id: str,
    payload: ConnectionPatchRequest,
    service: IntegrationService = Depends(get_service),
):
    return _run(lambda: service.patch_connection(workspace_id, connection_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/connections/{connection_id}/verify")
def verify_connection(workspace_id: str, connection_id: str, service: IntegrationService = Depends(get_service)):
    return _run(lambda: service.verify_connection(workspace_id, connection_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/connections/{connection_id}/assets")
def discover_assets(workspace_id: str, connection_id: str, service: IntegrationService = Depends(get_service)):
    return _run(lambda: {"assets": [item.model_dump(mode="json") for item in service.discover(workspace_id, connection_id)]})


@router.get("/workspaces/{workspace_id}/connections/{connection_id}/assets/{asset_id:path}")
def inspect_asset(workspace_id: str, connection_id: str, asset_id: str, service: IntegrationService = Depends(get_service)):
    return _run(lambda: service.inspect(workspace_id, connection_id, asset_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/connections/{connection_id}/assets/{asset_id:path}/register", status_code=201)
def register_asset(
    workspace_id: str,
    connection_id: str,
    asset_id: str,
    payload: RegisterAssetRequest,
    service: IntegrationService = Depends(get_service),
):
    payload.asset_id = asset_id
    return _run(lambda: service.register_asset(workspace_id, connection_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/connections/{connection_id}/operations")
def connection_operations(workspace_id: str, connection_id: str, service: IntegrationService = Depends(get_service)):
    return _run(lambda: service.operations(workspace_id, connection_id))


@router.get("/workspaces/{workspace_id}/connections/{connection_id}/audit")
def connection_audit(
    workspace_id: str,
    connection_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: IntegrationService = Depends(get_service),
):
    return _run(
        lambda: {
            "events": [
                item.model_dump(mode="json")
                for item in service.list_audit(workspace_id, connection_id=connection_id, limit=limit, offset=offset)
            ]
        }
    )
