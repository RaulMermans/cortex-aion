from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.ontology.schemas import (
    EntityPatchRequest,
    EntityWriteRequest,
    MappingMigrateRequest,
    MetricPatchRequest,
    MetricWriteRequest,
    OntologyPatchRequest,
    PublishRequest,
    RelationshipPatchRequest,
    RelationshipWriteRequest,
)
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
) -> OntologyService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    return OntologyService(session, workspaces, datasets)


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/ontology")
def get_ontology(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.get_document(workspace_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/ontology")
def patch_ontology(workspace_id: str, payload: OntologyPatchRequest, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.patch_ontology(workspace_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/ontology/validate")
def validate_ontology(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.validate(workspace_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/ontology/publish")
def publish_ontology(
    workspace_id: str,
    payload: PublishRequest | None = None,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.publish(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/revisions")
def list_revisions(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: {"revisions": [item.model_dump(mode="json") for item in service.list_revisions(workspace_id)]})


@router.get("/workspaces/{workspace_id}/ontology/revisions/{revision_id}")
def get_revision(workspace_id: str, revision_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.get_revision(workspace_id, revision_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/entities")
def list_entities(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: {"entities": [item.model_dump(mode="json") for item in service.list_entities(workspace_id)]})


@router.post("/workspaces/{workspace_id}/ontology/entities", status_code=201)
def create_entity(workspace_id: str, payload: EntityWriteRequest, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.create_entity(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/entities/{entity_id}")
def get_entity(workspace_id: str, entity_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.get_entity(workspace_id, entity_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/ontology/entities/{entity_id}")
def patch_entity(
    workspace_id: str,
    entity_id: str,
    payload: EntityPatchRequest,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.patch_entity(workspace_id, entity_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/ontology/entities/{entity_id}/archive")
def archive_entity(workspace_id: str, entity_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.archive_entity(workspace_id, entity_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/ontology/entities/{entity_id}/mapping/migrate")
def migrate_mapping(
    workspace_id: str,
    entity_id: str,
    payload: MappingMigrateRequest,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.migrate_mapping(workspace_id, entity_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/relationships")
def list_relationships(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: {"relationships": [item.model_dump(mode="json") for item in service.list_relationships(workspace_id)]})


@router.post("/workspaces/{workspace_id}/ontology/relationships", status_code=201)
def create_relationship(
    workspace_id: str,
    payload: RelationshipWriteRequest,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.create_relationship(workspace_id, payload).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/ontology/relationships/{relationship_id}")
def patch_relationship(
    workspace_id: str,
    relationship_id: str,
    payload: RelationshipPatchRequest,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.patch_relationship(workspace_id, relationship_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/metrics")
def list_metrics(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: {"metrics": [item.model_dump(mode="json") for item in service.list_metrics(workspace_id)]})


@router.post("/workspaces/{workspace_id}/ontology/metrics", status_code=201)
def create_metric(workspace_id: str, payload: MetricWriteRequest, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.create_metric(workspace_id, payload).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/ontology/metrics/{metric_id}")
def patch_metric(
    workspace_id: str,
    metric_id: str,
    payload: MetricPatchRequest,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.patch_metric(workspace_id, metric_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/graph")
def ontology_graph(workspace_id: str, service: OntologyService = Depends(get_service)):
    return _run(lambda: service.graph(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/ontology/context")
def ontology_context(
    workspace_id: str,
    revision_id: str | None = None,
    service: OntologyService = Depends(get_service),
):
    return _run(lambda: service.context(workspace_id, revision_id).model_dump(mode="json"))
