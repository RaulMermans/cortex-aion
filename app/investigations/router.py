from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.entities.service import EntityService
from app.intelligence.service import IntelligenceService
from app.investigations.schemas import (
    DecisionWriteRequest,
    EvidenceAttachRequest,
    FindingWriteRequest,
    FollowUpPatchRequest,
    FollowUpWriteRequest,
    HypothesisPatchRequest,
    HypothesisWriteRequest,
    InvestigationCreateRequest,
    InvestigationPatchRequest,
    TransitionRequest,
)
from app.investigations.service import InvestigationService
from app.ontology.service import OntologyService
from app.operations.service import OperationsService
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
) -> InvestigationService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    entities = EntityService(session, ontology, intelligence, settings)
    operations = OperationsService(session, workspaces, datasets)
    return InvestigationService(session, workspaces, intelligence, entities, datasets, operations, settings)


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/investigations")
def list_investigations(
    workspace_id: str,
    q: str | None = None,
    status: str | None = None,
    category: str | None = None,
    priority: str | None = None,
    owner_identity: str | None = None,
    sort: str = Query(default="updated_at"),
    service: InvestigationService = Depends(get_service),
):
    def _inner():
        payload = service.list_investigations(
            workspace_id,
            query=q,
            status=status,
            category=category,
            priority=priority,
            owner_identity=owner_identity,
            sort=sort,
        )
        return payload.model_dump(mode="json")

    return _run(_inner)


@router.get("/workspaces/{workspace_id}/investigations/activity")
def recent_activity(workspace_id: str, service: InvestigationService = Depends(get_service)):
    return _run(lambda: {"activity": [item.model_dump(mode="json") for item in service.recent_activity(workspace_id)]})


@router.post("/workspaces/{workspace_id}/investigations", status_code=201)
def create_investigation(
    workspace_id: str,
    payload: InvestigationCreateRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.create(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/investigations/{investigation_id}")
def get_investigation(workspace_id: str, investigation_id: str, service: InvestigationService = Depends(get_service)):
    return _run(lambda: service.get(workspace_id, investigation_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/investigations/{investigation_id}")
def patch_investigation(
    workspace_id: str,
    investigation_id: str,
    payload: InvestigationPatchRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.patch(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/investigations/{investigation_id}/transition")
def transition_investigation(
    workspace_id: str,
    investigation_id: str,
    payload: TransitionRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.transition(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/investigations/{investigation_id}/evidence")
def list_evidence(workspace_id: str, investigation_id: str, service: InvestigationService = Depends(get_service)):
    return _run(
        lambda: {"evidence": [item.model_dump(mode="json") for item in service.list_evidence(workspace_id, investigation_id)]}
    )


@router.post("/workspaces/{workspace_id}/investigations/{investigation_id}/evidence", status_code=201)
def attach_evidence(
    workspace_id: str,
    investigation_id: str,
    payload: EvidenceAttachRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.attach_evidence(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/investigations/{investigation_id}/hypotheses")
def list_hypotheses(workspace_id: str, investigation_id: str, service: InvestigationService = Depends(get_service)):
    return _run(lambda: {"hypotheses": [item.model_dump(mode="json") for item in service.get(workspace_id, investigation_id).hypotheses]})


@router.post("/workspaces/{workspace_id}/investigations/{investigation_id}/hypotheses", status_code=201)
def add_hypothesis(
    workspace_id: str,
    investigation_id: str,
    payload: HypothesisWriteRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.add_hypothesis(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/investigations/{investigation_id}/hypotheses/{hypothesis_id}")
def patch_hypothesis(
    workspace_id: str,
    investigation_id: str,
    hypothesis_id: str,
    payload: HypothesisPatchRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(
        lambda: service.patch_hypothesis(workspace_id, investigation_id, hypothesis_id, payload).model_dump(mode="json")
    )


@router.post("/workspaces/{workspace_id}/investigations/{investigation_id}/findings", status_code=201)
def add_finding(
    workspace_id: str,
    investigation_id: str,
    payload: FindingWriteRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.add_finding(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/investigations/{investigation_id}/decisions", status_code=201)
def add_decision(
    workspace_id: str,
    investigation_id: str,
    payload: DecisionWriteRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.add_decision(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/investigations/{investigation_id}/follow-ups", status_code=201)
def add_follow_up(
    workspace_id: str,
    investigation_id: str,
    payload: FollowUpWriteRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(lambda: service.add_follow_up(workspace_id, investigation_id, payload).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/investigations/{investigation_id}/follow-ups/{follow_up_id}")
def patch_follow_up(
    workspace_id: str,
    investigation_id: str,
    follow_up_id: str,
    payload: FollowUpPatchRequest,
    service: InvestigationService = Depends(get_service),
):
    return _run(
        lambda: service.patch_follow_up(workspace_id, investigation_id, follow_up_id, payload).model_dump(mode="json")
    )


@router.get("/workspaces/{workspace_id}/investigations/{investigation_id}/activity")
def investigation_activity(workspace_id: str, investigation_id: str, service: InvestigationService = Depends(get_service)):
    return _run(lambda: {"activity": [item.model_dump(mode="json") for item in service.activity(workspace_id, investigation_id)]})


@router.get("/workspaces/{workspace_id}/investigations/{investigation_id}/report")
def investigation_report(
    workspace_id: str,
    investigation_id: str,
    format: str = Query(default="json", alias="format"),
    service: InvestigationService = Depends(get_service),
):
    def _inner():
        media, body = service.report(workspace_id, investigation_id, "markdown" if format == "markdown" else "json")
        filename = "investigation.md" if format == "markdown" else "investigation.json"
        return Response(
            content=body,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return _run(_inner)


@router.get("/workspaces/{workspace_id}/investigations/{investigation_id}/context")
def investigation_context(workspace_id: str, investigation_id: str, service: InvestigationService = Depends(get_service)):
    return _run(lambda: service.context(workspace_id, investigation_id).model_dump(mode="json"))
