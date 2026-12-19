from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import load_settings
from app.customization.service import CustomizationService
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.entities.service import EntityService
from app.governance.service import GovernanceService
from app.integrations.service import IntegrationService
from app.intelligence.service import IntelligenceService
from app.investigations.service import InvestigationService
from app.ontology.service import OntologyService
from app.operations.service import OperationsService
from app.security.local_identity import LocalIdentity, resolve_local_identity
from app.workspaces.errors import WorkspaceError
from app.workspaces.service import WorkspaceService
from app.workspaces.templates import list_templates

router = APIRouter(prefix="/api/v1")


def get_identity() -> LocalIdentity:
    try:
        return resolve_local_identity(load_settings())
    except ValueError as exc:
        raise HTTPException(500, str(exc)) from None


def get_service(
    session: Session = Depends(session_dependency),
    identity: LocalIdentity = Depends(get_identity),
) -> CustomizationService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    entities = EntityService(session, ontology, intelligence, settings)
    operations = OperationsService(session, workspaces, datasets)
    investigations = InvestigationService(session, workspaces, intelligence, entities, datasets, operations, settings)
    integrations = IntegrationService(session, workspaces, datasets, settings)
    governance = GovernanceService(session, workspaces, investigations)
    return CustomizationService(
        session,
        workspaces,
        datasets,
        ontology,
        intelligence,
        entities,
        operations,
        investigations,
        integrations,
        governance,
        settings,
    )


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


@router.get("/templates")
def templates():
    return {"templates": [item.model_dump(mode="json") for item in list_templates()], "registry_version": 1}


@router.get("/workspaces/{workspace_id}/dashboard")
def dashboard(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.dashboard(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/onboarding")
def onboarding(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.onboarding(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/views")
def saved_views(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.saved_views(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/integrations/hub")
def integration_hub(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.integration_hub(workspace_id).model_dump(mode="json"))
