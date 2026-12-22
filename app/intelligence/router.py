from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import SessionDep
from app.intelligence.analysis import AnalysisService
from app.intelligence.schemas import (
    AnalysisRequest,
    AnalyticalQuery,
    BatchQueryRequest,
    DrilldownRequest,
    ExportRequest,
    GoldConnectRequest,
    RelationshipRequest,
    ViewPatchRequest,
    ViewWriteRequest,
)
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
    session: Session = SessionDep,
    identity: LocalIdentity = Depends(get_identity),
) -> IntelligenceService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    return IntelligenceService(session, ontology, settings)


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/intelligence/metrics")
def list_metrics(workspace_id: str, revision_id: str | None = None, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: {"metrics": [item.model_dump(mode="json") for item in service.list_metrics(workspace_id, revision_id)]})


@router.get("/workspaces/{workspace_id}/intelligence/live-gold")
def live_gold(workspace_id: str, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: {**service.live_retailsur(workspace_id), "semantic_state": service.live_gold_state(workspace_id)})


@router.post("/workspaces/{workspace_id}/intelligence/live-gold/connect")
def connect_live_gold(workspace_id: str, payload: GoldConnectRequest, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.connect_live_gold(workspace_id, agent_access=payload.agent_access))


@router.get("/workspaces/{workspace_id}/intelligence/overview")
def overview(workspace_id: str, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.overview(workspace_id).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/intelligence/query")
def query_metric(workspace_id: str, payload: AnalyticalQuery, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.query(workspace_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/intelligence/batch")
def batch_query(workspace_id: str, payload: BatchQueryRequest, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: {"results": [item.model_dump(mode="json") for item in service.batch(workspace_id, payload.queries)]})


@router.post("/workspaces/{workspace_id}/intelligence/analyze")
def analyze(
    workspace_id: str, payload: AnalysisRequest, refresh: bool = False, service: IntelligenceService = Depends(get_service)
):
    service.reuse_recent = not refresh
    return _run(lambda: AnalysisService(service).analyze(workspace_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/intelligence/relationship")
def relationship(workspace_id: str, payload: RelationshipRequest, service: IntelligenceService = Depends(get_service)):
    service.reuse_recent = True
    return _run(lambda: AnalysisService(service).relationship(workspace_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/intelligence/drilldown")
def drilldown(workspace_id: str, payload: DrilldownRequest, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.drilldown(workspace_id, payload))


@router.post("/workspaces/{workspace_id}/intelligence/export")
def export_result(workspace_id: str, payload: ExportRequest, service: IntelligenceService = Depends(get_service)):
    def _export():
        body, media, filename = service.export(workspace_id, payload)
        return Response(
            content=body,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return _run(_export)


@router.get("/workspaces/{workspace_id}/intelligence/views")
def list_views(workspace_id: str, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: {"views": [item.model_dump(mode="json") for item in service.list_views(workspace_id)]})


@router.post("/workspaces/{workspace_id}/intelligence/views", status_code=201)
def create_view(workspace_id: str, payload: ViewWriteRequest, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.create_view(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/intelligence/views/{view_id}")
def get_view(workspace_id: str, view_id: str, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.get_view(workspace_id, view_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/intelligence/views/{view_id}")
def patch_view(
    workspace_id: str,
    view_id: str,
    payload: ViewPatchRequest,
    service: IntelligenceService = Depends(get_service),
):
    return _run(lambda: service.patch_view(workspace_id, view_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/intelligence/views/{view_id}/duplicate", status_code=201)
def duplicate_view(workspace_id: str, view_id: str, service: IntelligenceService = Depends(get_service)):
    return _run(lambda: service.duplicate_view(workspace_id, view_id).model_dump(mode="json"))


@router.delete("/workspaces/{workspace_id}/intelligence/views/{view_id}", status_code=204)
def delete_view(workspace_id: str, view_id: str, service: IntelligenceService = Depends(get_service)):
    _run(lambda: service.delete_view(workspace_id, view_id))
    return Response(status_code=204)
