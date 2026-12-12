from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.entities.schemas import (
    ObjectSearchRequest,
    RecordQueryRequest,
    RelatedQueryRequest,
    SegmentPatchRequest,
    SegmentWriteRequest,
)
from app.entities.service import EntityService
from app.intelligence.service import IntelligenceService
from app.ontology.service import OntologyService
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
) -> EntityService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    service = EntityService(session, ontology, intelligence, settings)
    return service


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/entities")
def list_entities(workspace_id: str, revision_id: str | None = None, service: EntityService = Depends(get_service)):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.list_entities(workspace_id, revision_id)

    return _run(_inner)


@router.post("/workspaces/{workspace_id}/entities/search")
def search_objects(workspace_id: str, payload: ObjectSearchRequest, service: EntityService = Depends(get_service)):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.search_objects(workspace_id, payload).model_dump(mode="json")

    return _run(_inner)


@router.get("/workspaces/{workspace_id}/entities/segments")
def list_segments(workspace_id: str, service: EntityService = Depends(get_service)):
    return _run(lambda: {"segments": [item.model_dump(mode="json") for item in service.list_segments(workspace_id)]})


@router.post("/workspaces/{workspace_id}/entities/segments", status_code=201)
def create_segment(workspace_id: str, payload: SegmentWriteRequest, service: EntityService = Depends(get_service)):
    return _run(lambda: service.create_segment(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/entities/segments/{segment_id}")
def get_segment(workspace_id: str, segment_id: str, service: EntityService = Depends(get_service)):
    return _run(lambda: service.get_segment(workspace_id, segment_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/entities/segments/{segment_id}")
def patch_segment(
    workspace_id: str,
    segment_id: str,
    payload: SegmentPatchRequest,
    service: EntityService = Depends(get_service),
):
    return _run(lambda: service.patch_segment(workspace_id, segment_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/entities/segments/{segment_id}/duplicate", status_code=201)
def duplicate_segment(workspace_id: str, segment_id: str, service: EntityService = Depends(get_service)):
    return _run(lambda: service.duplicate_segment(workspace_id, segment_id).model_dump(mode="json"))


@router.delete("/workspaces/{workspace_id}/entities/segments/{segment_id}", status_code=204)
def delete_segment(workspace_id: str, segment_id: str, service: EntityService = Depends(get_service)):
    _run(lambda: service.delete_segment(workspace_id, segment_id))
    return Response(status_code=204)


@router.get("/workspaces/{workspace_id}/entities/{entity_id}")
def get_entity(workspace_id: str, entity_id: str, revision_id: str | None = None, service: EntityService = Depends(get_service)):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.get_entity(workspace_id, entity_id, revision_id).model_dump(mode="json")

    return _run(_inner)


@router.post("/workspaces/{workspace_id}/entities/{entity_id}/records/query")
def query_records(
    workspace_id: str,
    entity_id: str,
    payload: RecordQueryRequest,
    service: EntityService = Depends(get_service),
):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.query_records(workspace_id, entity_id, payload).model_dump(mode="json")

    return _run(_inner)


@router.get("/workspaces/{workspace_id}/entities/{entity_id}/records/{record_identity}")
def get_record(
    workspace_id: str,
    entity_id: str,
    record_identity: str,
    revision_id: str | None = None,
    service: EntityService = Depends(get_service),
):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.get_record(workspace_id, entity_id, record_identity, revision_id).model_dump(mode="json")

    return _run(_inner)


@router.get("/workspaces/{workspace_id}/entities/{entity_id}/records/{record_identity}/context")
def record_context(
    workspace_id: str,
    entity_id: str,
    record_identity: str,
    revision_id: str | None = None,
    service: EntityService = Depends(get_service),
):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.record_context(workspace_id, entity_id, record_identity, revision_id).model_dump(mode="json")

    return _run(_inner)


@router.post("/workspaces/{workspace_id}/entities/{entity_id}/records/{record_identity}/related/query")
def query_related(
    workspace_id: str,
    entity_id: str,
    record_identity: str,
    payload: RelatedQueryRequest,
    service: EntityService = Depends(get_service),
):
    def _inner():
        service.seed_presentations(workspace_id)
        return service.query_related(workspace_id, entity_id, record_identity, payload).model_dump(mode="json")

    return _run(_inner)
