from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import SessionDep
from app.operations.schemas import AlertAckRequest, FreshnessPolicyWrite, PipelinePatchRequest, PipelineWriteRequest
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
    session: Session = SessionDep,
    identity: LocalIdentity = Depends(get_identity),
) -> OperationsService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    return OperationsService(session, workspaces, datasets)


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/operations/overview")
def overview(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.overview(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/pipelines")
def list_pipelines(
    workspace_id: str,
    include_archived: bool = False,
    service: OperationsService = Depends(get_service),
):
    return _run(
        lambda: {
            "pipelines": [item.model_dump(mode="json") for item in service.list_pipelines(workspace_id, include_archived=include_archived)]
        }
    )


@router.post("/workspaces/{workspace_id}/operations/pipelines", status_code=201)
def register_pipeline(workspace_id: str, payload: PipelineWriteRequest, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.register_pipeline(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/pipelines/{pipeline_id}")
def get_pipeline(workspace_id: str, pipeline_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.get_pipeline(workspace_id, pipeline_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/operations/pipelines/{pipeline_id}")
def patch_pipeline(
    workspace_id: str,
    pipeline_id: str,
    payload: PipelinePatchRequest,
    service: OperationsService = Depends(get_service),
):
    return _run(lambda: service.patch_pipeline(workspace_id, pipeline_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/pipelines/{pipeline_id}/runs")
def list_pipeline_runs(workspace_id: str, pipeline_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: {"runs": [item.model_dump(mode="json") for item in service.list_runs(workspace_id, pipeline_id)]})


@router.get("/workspaces/{workspace_id}/operations/runs/{run_id}")
def get_run(workspace_id: str, run_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.get_run(workspace_id, run_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/observed-runs")
def observed_runs(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.observed_runs(workspace_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/operations/observed-runs/refresh")
def refresh_observed_runs(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.refresh_observed_runs(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/lineage")
def lineage(workspace_id: str, asset_id: str | None = None, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.lineage(workspace_id, asset_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/quality")
def quality(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.quality(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/freshness")
def freshness(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: {"datasets": [item.model_dump(mode="json") for item in service.freshness(workspace_id)]})


@router.post("/workspaces/{workspace_id}/operations/freshness", status_code=201)
def upsert_freshness(workspace_id: str, payload: FreshnessPolicyWrite, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.upsert_freshness(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/alerts")
def alerts(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: {"alerts": [item.model_dump(mode="json") for item in service.alerts(workspace_id)]})


@router.post("/workspaces/{workspace_id}/operations/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    workspace_id: str,
    alert_id: str,
    payload: AlertAckRequest | None = None,
    service: OperationsService = Depends(get_service),
):
    note = payload.note if payload else None
    return _run(lambda: service.acknowledge_alert(workspace_id, alert_id, note).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/providers")
def providers(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: {"providers": [item.model_dump(mode="json") for item in service.providers(workspace_id)]})


@router.get("/workspaces/{workspace_id}/operations/context")
def operations_context(workspace_id: str, service: OperationsService = Depends(get_service)):
    return _run(lambda: service.context(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/operations/observations")
def observations(workspace_id: str, service: OperationsService = Depends(get_service)):
    def _inner():
        rows = service.observations(workspace_id)
        return {
            "observations": [
                {
                    "id": row.id,
                    "category": row.category,
                    "title": row.title,
                    "description": row.description,
                    "severity": row.severity,
                    "observed_at": row.observed_at.isoformat() if row.observed_at else None,
                    "value": row.value_json,
                    "provenance": row.provenance_kind,
                    "evidence_reference": row.evidence_reference,
                }
                for row in rows
            ]
        }

    return _run(_inner)
