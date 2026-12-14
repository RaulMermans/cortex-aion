from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agent.foundry_tools import foundry_tool_artifact
from app.agent.schemas import (
    ContextResolveRequest,
    ConversationCreateRequest,
    ConversationPatchRequest,
    ToolExecuteRequest,
    TurnCreateRequest,
)
from app.agent.service import AgentService
from app.config import load_settings
from app.datasets.service import DatasetService
from app.db.session import session_dependency
from app.entities.service import EntityService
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
) -> AgentService:
    settings = load_settings()
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    entities = EntityService(session, ontology, intelligence, settings)
    operations = OperationsService(session, workspaces, datasets)
    investigations = InvestigationService(session, workspaces, intelligence, entities, datasets, operations, settings)
    return AgentService(
        session,
        workspaces,
        ontology,
        intelligence,
        entities,
        datasets,
        operations,
        investigations,
        settings,
    )


def _raise(exc: WorkspaceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


def _run(fn):
    try:
        return fn()
    except WorkspaceError as exc:
        _raise(exc)
        raise


@router.get("/workspaces/{workspace_id}/agent/status")
def agent_status(workspace_id: str, service: AgentService = Depends(get_service)):
    return _run(lambda: service.status(workspace_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/agent/tools")
def agent_tools(workspace_id: str, service: AgentService = Depends(get_service)):
    def inner():
        status = service.status(workspace_id)
        return {
            "tools": [item.model_dump(mode="json") for item in status.tools],
            "foundry_connected": status.foundry_connected,
            "foundry_tools_enabled": status.foundry_tools_enabled,
            "foundry": foundry_tool_artifact(service.settings),
        }

    return _run(inner)


@router.post("/workspaces/{workspace_id}/agent/context/resolve")
def resolve_context(
    workspace_id: str, payload: ContextResolveRequest, service: AgentService = Depends(get_service)
):
    return _run(lambda: service.resolve_context(workspace_id, payload).model_dump(mode="json"))


@router.post("/workspaces/{workspace_id}/agent/tools/execute")
def execute_tool(workspace_id: str, payload: ToolExecuteRequest, service: AgentService = Depends(get_service)):
    return _run(lambda: service.execute_tool(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/agent/conversations")
def list_conversations(
    workspace_id: str,
    include_archived: bool = Query(default=False),
    limit: int = Query(default=40, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: AgentService = Depends(get_service),
):
    def inner():
        items = service.list_conversations(
            workspace_id, include_archived=include_archived, limit=limit, offset=offset
        )
        return {"conversations": [item.model_dump(mode="json") for item in items], "limit": limit, "offset": offset}

    return _run(inner)


@router.post("/workspaces/{workspace_id}/agent/conversations", status_code=201)
def create_conversation(
    workspace_id: str, payload: ConversationCreateRequest, service: AgentService = Depends(get_service)
):
    return _run(lambda: service.create_conversation(workspace_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/agent/conversations/{conversation_id}")
def get_conversation(workspace_id: str, conversation_id: str, service: AgentService = Depends(get_service)):
    return _run(lambda: service.get_conversation(workspace_id, conversation_id).model_dump(mode="json"))


@router.patch("/workspaces/{workspace_id}/agent/conversations/{conversation_id}")
def patch_conversation(
    workspace_id: str,
    conversation_id: str,
    payload: ConversationPatchRequest,
    service: AgentService = Depends(get_service),
):
    return _run(lambda: service.patch_conversation(workspace_id, conversation_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/agent/conversations/{conversation_id}/messages")
def list_messages(workspace_id: str, conversation_id: str, service: AgentService = Depends(get_service)):
    def inner():
        detail = service.get_conversation(workspace_id, conversation_id)
        return {"messages": [item.model_dump(mode="json") for item in detail.messages], "truncated": True}

    return _run(inner)


@router.post("/workspaces/{workspace_id}/agent/conversations/{conversation_id}/turns", status_code=201)
def create_turn(
    workspace_id: str,
    conversation_id: str,
    payload: TurnCreateRequest,
    service: AgentService = Depends(get_service),
):
    return _run(lambda: service.create_turn(workspace_id, conversation_id, payload).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/agent/turns/{turn_id}")
def get_turn(workspace_id: str, turn_id: str, service: AgentService = Depends(get_service)):
    return _run(lambda: service.get_turn(workspace_id, turn_id).model_dump(mode="json"))


@router.get("/workspaces/{workspace_id}/agent/turns/{turn_id}/events")
def list_events(workspace_id: str, turn_id: str, service: AgentService = Depends(get_service)):
    def inner():
        events = service.list_events(workspace_id, turn_id)
        return {"events": [item.model_dump(mode="json") for item in events]}

    return _run(inner)
