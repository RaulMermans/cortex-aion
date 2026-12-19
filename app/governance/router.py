from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.entities.service import EntityService
from app.governance.schemas import ProposalCreateRequest, ProposalDecisionRequest, ProposalPatchRequest
from app.governance.service import GovernanceService
from app.intelligence.service import IntelligenceService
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
) -> GovernanceService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    entities = EntityService(session, ontology, intelligence, settings)
    operations = OperationsService(session, workspaces, datasets)
    investigations = InvestigationService(session, workspaces, intelligence, entities, datasets, operations, settings)
    return GovernanceService(session, workspaces, investigations)


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


@router.get("/workspaces/{workspace_id}/governance/overview")
def governance_overview(workspace_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.overview(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/governance/audit")
def governance_audit(
    workspace_id: str,
    proposal_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: GovernanceService = Depends(get_service),
):
    return _run(
        lambda: {
            "events": [
                item.model_dump(mode="json")
                for item in service.list_audit(workspace_id, proposal_id=proposal_id, limit=limit, offset=offset)
            ]
        }
    )


@router.get("/workspaces/{workspace_id}/actions")
def list_actions(workspace_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: {"actions": [item.model_dump(mode="json") for item in service.list_actions(workspace_id)]})


@router.get("/workspaces/{workspace_id}/actions/{action_id}")
def get_action(workspace_id: str, action_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.get_action_definition(workspace_id, action_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/actions/{action_id}/policy")
def action_policy(workspace_id: str, action_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.evaluate(workspace_id, action_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/proposals")
def list_proposals(
    workspace_id: str,
    status: str = "",
    action_id: str = "",
    risk: str = "",
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: GovernanceService = Depends(get_service),
):
    return _run(
        lambda: service.list_proposals(
            workspace_id, status=status, action_id=action_id, risk=risk, limit=limit, offset=offset
        ).model_dump(mode="json")
    )


@router.post("/workspaces/{workspace_id}/proposals", status_code=201)
def create_proposal(workspace_id: str, payload: ProposalCreateRequest, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.create_proposal(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/proposals/{proposal_id}")
def get_proposal(workspace_id: str, proposal_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.get_proposal(workspace_id, proposal_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/proposals/{proposal_id}")
def patch_proposal(
    workspace_id: str,
    proposal_id: str,
    payload: ProposalPatchRequest,
    service: GovernanceService = Depends(get_service),
):
    return _run(lambda: service.patch_proposal(workspace_id, proposal_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/validate")
def validate_proposal(workspace_id: str, proposal_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.validate(workspace_id, proposal_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/submit")
def submit_proposal(workspace_id: str, proposal_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.submit(workspace_id, proposal_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/approve")
def approve_proposal(
    workspace_id: str,
    proposal_id: str,
    payload: ProposalDecisionRequest,
    service: GovernanceService = Depends(get_service),
):
    return _run(lambda: service.approve(workspace_id, proposal_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/reject")
def reject_proposal(
    workspace_id: str,
    proposal_id: str,
    payload: ProposalDecisionRequest,
    service: GovernanceService = Depends(get_service),
):
    return _run(lambda: service.reject(workspace_id, proposal_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/cancel")
def cancel_proposal(workspace_id: str, proposal_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.cancel(workspace_id, proposal_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/execute")
def execute_proposal(workspace_id: str, proposal_id: str, service: GovernanceService = Depends(get_service)):
    return _run(lambda: service.execute(workspace_id, proposal_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/proposals/{proposal_id}/audit")
def proposal_audit(workspace_id: str, proposal_id: str, service: GovernanceService = Depends(get_service)):
    return _run(
        lambda: {
            "events": [item.model_dump(mode="json") for item in service.list_audit(workspace_id, proposal_id=proposal_id)]
        }
    )
