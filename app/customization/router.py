from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.config import load_settings
from app.customization.reports import ReportRequest, to_markdown
from app.customization.service import CustomizationService
from app.datasets.service import DatasetService
from app.db.session import SessionDep
from app.entities.service import EntityService
from app.governance.service import GovernanceService
from app.integrations.service import IntegrationService
from app.intelligence.schemas import CompareWith, PeriodPreset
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
    session: Session = SessionDep,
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
def dashboard(
    workspace_id: str,
    period: PeriodPreset = "28d",
    compare: CompareWith = "previous_period",
    date_from: date | None = None,
    date_to: date | None = None,
    refresh: bool = False,
    service: CustomizationService = Depends(get_service),
):
    options = {"period": period, "compare": compare, "date_from": date_from, "date_to": date_to, "refresh": refresh}
    return _run(lambda: service.dashboard(workspace_id, **options).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/reports/render")
def render_report(workspace_id: str, payload: ReportRequest, service: CustomizationService = Depends(get_service)):
    document = _run(lambda: service.report(workspace_id, payload))
    if payload.format == "markdown":
        return PlainTextResponse(to_markdown(document), media_type="text/markdown")
    return document.model_dump(mode="json")


@router.get("/workspaces/{workspace_id}/onboarding")
def onboarding(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.onboarding(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/views")
def saved_views(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.saved_views(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/integrations/hub")
def integration_hub(workspace_id: str, service: CustomizationService = Depends(get_service)):
    return _run(lambda: service.integration_hub(workspace_id).model_dump(mode="json"))
