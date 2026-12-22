from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import load_settings
from app.db.session import SessionDep
from app.modules.registry import MODULES
from app.modules.schemas import ModuleCatalogResponse
from app.security.local_identity import LocalIdentity, resolve_local_identity
from app.workspaces.errors import WorkspaceError
from app.workspaces.schemas import (
    PreferencesPatch,
    PreferencesResponse,
    TemplateApplyRequest,
    UserPreferencePatch,
    WorkspaceConfigurationPatch,
    WorkspaceContext,
    WorkspaceCreateRequest,
    WorkspaceDetail,
    WorkspaceUpdateRequest,
    WorkspacesResponse,
)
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
) -> WorkspaceService:
    return WorkspaceService(session, identity)


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message},
    ) from exc


@router.get("/modules", response_model=ModuleCatalogResponse)
def list_modules() -> ModuleCatalogResponse:
    return ModuleCatalogResponse(modules=list(MODULES))


@router.get("/workspaces", response_model=WorkspacesResponse)
def list_workspaces(
    include_archived: bool = Query(default=False),
    service: WorkspaceService = Depends(get_service),
) -> WorkspacesResponse:
    try:
        return WorkspacesResponse(workspaces=service.list_workspaces(include_archived=include_archived))
    except WorkspaceError as exc:
        _raise(exc)
        raise  # pragma: no cover


@router.post("/workspaces", response_model=WorkspaceDetail, status_code=201)
def create_workspace(
    payload: WorkspaceCreateRequest,
    service: WorkspaceService = Depends(get_service),
) -> WorkspaceDetail:
    try:
        return service.create(payload)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/slug/{slug}", response_model=WorkspaceDetail)
def get_workspace_by_slug(slug: str, service: WorkspaceService = Depends(get_service)) -> WorkspaceDetail:
    try:
        return service.get_by_slug(slug)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}", response_model=WorkspaceDetail)
def get_workspace(workspace_id: str, service: WorkspaceService = Depends(get_service)) -> WorkspaceDetail:
    try:
        return service.get(workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceDetail)
def patch_workspace(
    workspace_id: str,
    payload: WorkspaceUpdateRequest,
    service: WorkspaceService = Depends(get_service),
) -> WorkspaceDetail:
    try:
        return service.update_metadata(workspace_id, payload)
    except WorkspaceError as extra:
        _raise(extra)
        raise


@router.post("/workspaces/{workspace_id}/archive", response_model=WorkspaceDetail)
def archive_workspace(workspace_id: str, service: WorkspaceService = Depends(get_service)) -> WorkspaceDetail:
    try:
        return service.archive(workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.post("/workspaces/{workspace_id}/restore", response_model=WorkspaceDetail)
def restore_workspace(workspace_id: str, service: WorkspaceService = Depends(get_service)) -> WorkspaceDetail:
    try:
        return service.restore(workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/configuration")
def get_configuration(workspace_id: str, service: WorkspaceService = Depends(get_service)):
    try:
        return service.get(workspace_id).configuration
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.patch("/workspaces/{workspace_id}/configuration", response_model=WorkspaceDetail)
def patch_configuration(
    workspace_id: str,
    payload: WorkspaceConfigurationPatch,
    service: WorkspaceService = Depends(get_service),
) -> WorkspaceDetail:
    try:
        return service.update_configuration(workspace_id, payload)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/preferences")
def get_workspace_user_preferences(workspace_id: str, service: WorkspaceService = Depends(get_service)):
    try:
        return service.get_user_preferences(workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.patch("/workspaces/{workspace_id}/preferences")
def patch_workspace_user_preferences(
    workspace_id: str,
    payload: UserPreferencePatch,
    service: WorkspaceService = Depends(get_service),
):
    try:
        return service.patch_user_preferences(workspace_id, payload)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.post("/workspaces/{workspace_id}/templates/apply", response_model=WorkspaceDetail)
def apply_workspace_template(
    workspace_id: str,
    payload: TemplateApplyRequest,
    service: WorkspaceService = Depends(get_service),
) -> WorkspaceDetail:
    try:
        return service.apply_template(workspace_id, payload)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/modules")
def get_modules(workspace_id: str, service: WorkspaceService = Depends(get_service)):
    try:
        return {"modules": service.get(workspace_id).modules}
    except WorkspaceError as extra:
        _raise(extra)
        raise


@router.get("/workspaces/{workspace_id}/capabilities")
def get_workspace_capabilities(workspace_id: str, service: WorkspaceService = Depends(get_service)):
    try:
        detail = service.get(workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise
    capabilities = [
        {
            "id": f"workspace.module.{module.id}",
            "title": module.display_name,
            "state": "planned" if module.availability == "planned" else ("unavailable" if module.availability != "enabled" else "available"),
            "provenance": "n/a",
            "notes": module.availability_reason or module.description,
        }
        for module in detail.modules
    ]
    capabilities.insert(
        0,
        {
            "id": "workspace.data",
            "title": "Data provider",
            "state": "historical" if detail.data_provider.kind == "historical_evidence" else "unavailable",
            "provenance": "historical_documented" if detail.data_provider.kind == "historical_evidence" else "unavailable",
            "notes": detail.data_provider.notes,
        },
    )
    capabilities.append(
        {
            "id": "workspace.agent",
            "title": "Aion Agent",
            "state": "unavailable",
            "provenance": "planned",
            "notes": detail.agent_provider.notes,
        },
    )
    return {"workspace_id": detail.id, "capabilities": capabilities}


@router.get("/workspaces/{workspace_id}/context", response_model=WorkspaceContext)
def get_context(workspace_id: str, service: WorkspaceService = Depends(get_service)) -> WorkspaceContext:
    try:
        return service.context(workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/preferences", response_model=PreferencesResponse)
def get_preferences(service: WorkspaceService = Depends(get_service)) -> PreferencesResponse:
    return service.get_preferences()


@router.patch("/preferences", response_model=PreferencesResponse)
def patch_preferences(
    payload: PreferencesPatch,
    service: WorkspaceService = Depends(get_service),
) -> PreferencesResponse:
    try:
        return service.set_preferences(payload.preferred_workspace_id)
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/bootstrap")
def bootstrap(service: WorkspaceService = Depends(get_service)):
    prefs = service.get_preferences()
    workspaces = service.list_workspaces()
    return {
        "public_demo": load_settings().public_demo,
        "identity_id": prefs.identity_id,
        "identity_name": prefs.identity_name,
        "preferred_workspace_id": prefs.preferred_workspace_id,
        "preferred_workspace_slug": prefs.preferred_workspace_slug,
        "default_workspace_slug": service.default_workspace_slug(),
        "workspaces": [item.model_dump(mode="json") for item in workspaces],
        "modules": [module.model_dump() for module in MODULES],
    }
