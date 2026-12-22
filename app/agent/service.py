from __future__ import annotations

from datetime import timedelta
import logging
from time import monotonic
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agent.context import ContextAssembler
from app.agent.citations import parse_and_validate_citations
from app.agent.errors import (
    ConversationNotFound,
    DuplicateTurnError,
    HarnessDisabledError,
    InvalidAgentRequest,
    ToolEndpointDisabledError,
    TurnNotFound,
)
from app.agent.schemas import (
    AgentStatusResponse,
    AgentTurn,
    AssembledContext,
    ContextResolveRequest,
    ConversationCreateRequest,
    ConversationDetail,
    ConversationMessage,
    ConversationPatchRequest,
    ConversationSummary,
    EvidenceReference,
    ExecutionEvent,
    MessageCitation,
    ToolExecuteRequest,
    ToolResult,
    TurnCreateRequest,
)
from app.agent.tools import ToolDispatcher, catalog
from app.config import Settings
from app.db.models import (
    AgentExecutionEventRecord,
    AgentTurnRecord,
    ConversationMessageRecord,
    ConversationRecord,
    utcnow,
)
from app.limits import LimitExceeded, expensive
from app.observability import log_event
from app.integrations.service import IntegrationService
from app.providers.agent import AgentTurnOutcome, AgentTurnRequest, UnavailableFoundryProvider
from app.providers.foundry import resolve_foundry_runtime
from app.workspaces.errors import WorkspaceError, WorkspaceForbidden

logger = logging.getLogger("cortex.agent")

OPEN_TURN_STATUSES = {"created", "awaiting_provider", "processing"}
# Tool calls can outlive the Foundry deadline, so allow for them before calling a turn abandoned.
INTERRUPTED_GRACE_SECONDS = 120
# Failures that leave the native conversation complete, so the next turn can continue it.
RESUMABLE_FAILURES = {"foundry_incomplete_response", "foundry_output_limit"}
FOUNDRY_UNAVAILABLE_DETAIL = (
    "Microsoft Foundry agent is not connected. The user message was stored. "
    "No assistant answer was generated."
)


def _selected_evidence(snapshot: dict[str, Any]) -> list[EvidenceReference]:
    """The observation the person selected can be cited like anything a tool returned."""
    return [
        EvidenceReference(
            id=item["cite_as"],
            kind=item["kind"],
            title=item.get("metric_name"),
            resource_id=item.get("metric_id"),
            ontology_revision_id=item.get("ontology_revision_id"),
            dataset_version_id=item.get("dataset_version_id"),
            provenance=item.get("data_kind"),
        )
        for item in snapshot["resource"]["relevant_evidence"]
        if item.get("cite_as")
    ]


class AgentService:
    def __init__(
        self,
        session: Session,
        workspaces,
        ontology,
        intelligence,
        entities,
        datasets,
        operations,
        investigations,
        settings: Settings,
    ) -> None:
        self.session = session
        self.workspaces = workspaces
        self.ontology = ontology
        self.intelligence = intelligence
        self.entities = entities
        self.datasets = datasets
        self.operations = operations
        self.integrations = IntegrationService(session, workspaces, datasets, settings)
        self.investigations = investigations
        self.settings = settings
        self.context = ContextAssembler(self)
        self.tools = ToolDispatcher(self)
        self.provider = resolve_foundry_runtime(settings)

    def require_module(self, workspace_id: str, module_id: str) -> None:
        detail = self.workspaces.get(workspace_id)
        match = next((item for item in detail.modules if item.id == module_id), None)
        if match is None or not match.enabled or match.availability not in {"enabled", "planned"}:
            if match is not None and match.availability == "disabled":
                raise WorkspaceForbidden(f"Module {module_id} is disabled in this workspace.")
            raise InvalidAgentRequest(f"Module {module_id} is not available in this workspace.")

    def status(self, workspace_id: str) -> AgentStatusResponse:
        detail = self.workspaces.get(workspace_id)
        availability = self.provider.availability()
        configured = not isinstance(self.provider, UnavailableFoundryProvider)
        last = self.session.scalar(
            select(AgentTurnRecord).join(ConversationRecord, AgentTurnRecord.conversation_id == ConversationRecord.id)
            .where(AgentTurnRecord.workspace_id == detail.id, ConversationRecord.owner_identity == self.workspaces.identity.id,
                   AgentTurnRecord.provider_mode == "foundry")
            .order_by(AgentTurnRecord.started_at.desc()).limit(1)
        ) if configured else None
        connected = bool(last and last.status == "completed")
        tools_verified = False
        if last and last.status == "completed":
            tools_verified = any(
                event.event_type == "tool_execution_completed" and event.status == "ok"
                for event in self.session.scalars(
                    select(AgentExecutionEventRecord).where(AgentExecutionEventRecord.turn_id == last.id)
                )
            )
        if last and last.error_code == "foundry_rate_limited":
            availability = availability.model_copy(update={"available": False, "reason": "rate_limited", "detail": "The last observed Foundry invocation was rate limited."})
        elif tools_verified:
            availability = availability.model_copy(update={"available": True, "reason": "tools_verified", "detail": "Last observed live turn completed with authorized business tool execution."})
        elif connected:
            availability = availability.model_copy(update={"available": True, "reason": "verified_turn", "detail": "Last observed live turn completed. Tool integration is not yet verified."})
        elif self.settings.harness_permitted():
            availability = availability.model_copy(update={"reason": availability.reason, "detail": availability.detail})
        pending = []
        if not configured:
            pending.extend(["Foundry project endpoint", "Agent identity and invocation"])
        if configured and not self.settings.foundry_tools_enabled:
            pending.append("Enable CORTEX_FOUNDRY_TOOLS_ENABLED after portal tool registration")
        pending.append("Streaming protocol")
        return AgentStatusResponse(
            application_available=any(item.id == "agent" and item.enabled for item in detail.modules),
            foundry_connected=connected,
            harness_enabled=self.settings.harness_permitted(),
            provider=availability.model_dump(),
            tools=catalog(),
            limitations=[
                "Foundry is opt-in. Business tools stay disabled until CORTEX_FOUNDRY_TOOLS_ENABLED is set." if configured else "Microsoft Foundry is not configured.",
                "Read-only business tools execute existing application services.",
                "The development harness cannot run in production-like environments and is not a Foundry fallback.",
                "Conversations are private to the creating identity.",
            ],
            pending_integration=pending,
            development_mode=not self.settings.deployed,
            foundry_tools_enabled=self.settings.foundry_tools_enabled,
        )

    def resolve_context(self, workspace_id: str, payload: ContextResolveRequest) -> AssembledContext:
        self.workspaces.get(workspace_id)
        return self.context.resolve(workspace_id, payload, harness_enabled=self.settings.agent_harness_enabled)

    def execute_tool(self, workspace_id: str, payload: ToolExecuteRequest) -> ToolResult:
        if not self.settings.development_tool_endpoint_permitted():
            raise ToolEndpointDisabledError("Direct tool execution is disabled outside local development.")
        self.workspaces.get(workspace_id)
        return self.tools.execute(workspace_id, payload.tool_name, payload.arguments)

    def list_conversations(
        self,
        workspace_id: str,
        *,
        include_archived: bool = False,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[ConversationSummary]:
        workspace = self.workspaces.get(workspace_id)
        page = min(limit or self.settings.agent_conversation_page_size, 100)
        stmt = select(ConversationRecord).where(
            ConversationRecord.workspace_id == workspace.id,
            ConversationRecord.owner_identity == self.workspaces.identity.id,
        )
        if not include_archived:
            stmt = stmt.where(ConversationRecord.archived_at.is_(None))
        rows = list(
            self.session.scalars(
                stmt.order_by(ConversationRecord.updated_at.desc()).offset(max(offset, 0)).limit(page)
            )
        )
        return [self._summary(item) for item in rows]

    def create_conversation(self, workspace_id: str, payload: ConversationCreateRequest) -> ConversationDetail:
        workspace = self.workspaces.get(workspace_id)
        row = ConversationRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            owner_identity=self.workspaces.identity.id,
            title=payload.title or "New conversation",
            provider_mode="foundry_unavailable",
        )
        self.session.add(row)
        self.session.flush()
        return self.get_conversation(workspace.id, row.id)

    def get_conversation(self, workspace_id: str, conversation_id: str) -> ConversationDetail:
        row = self._owned(workspace_id, conversation_id)
        message_limit = self.settings.agent_message_page_size
        messages = list(
            self.session.scalars(
                select(ConversationMessageRecord)
                .where(ConversationMessageRecord.conversation_id == row.id)
                .order_by(ConversationMessageRecord.created_at.desc())
                .limit(message_limit)
            )
        )
        messages.reverse()
        turns = list(
            self.session.scalars(
                select(AgentTurnRecord)
                .where(AgentTurnRecord.conversation_id == row.id)
                .order_by(AgentTurnRecord.started_at.desc())
                .limit(20)
            )
        )
        turns.reverse()
        return ConversationDetail(
            **self._summary(row).model_dump(),
            messages=[self._message(item) for item in messages],
            turns=[self.get_turn(workspace_id, item.id) for item in turns],
        )

    def patch_conversation(
        self, workspace_id: str, conversation_id: str, payload: ConversationPatchRequest
    ) -> ConversationDetail:
        row = self._owned(workspace_id, conversation_id)
        if payload.title is not None:
            row.title = payload.title
        if payload.archived is True:
            row.archived_at = utcnow()
        elif payload.archived is False:
            row.archived_at = None
        row.updated_at = utcnow()
        self.session.flush()
        return self.get_conversation(workspace_id, row.id)

    def create_turn(self, workspace_id: str, conversation_id: str, payload: TurnCreateRequest) -> AgentTurn:
        row = self._owned(workspace_id, conversation_id)
        if row.archived_at is not None:
            raise InvalidAgentRequest("Archived conversations cannot accept turns.")
        if payload.harness_scenario and not self.settings.harness_permitted():
            raise HarnessDisabledError("The development harness is disabled. It is not a Foundry fallback.")
        existing = self._submitted_turn(row.id, payload.idempotency_key)
        if existing is not None:
            return self.get_turn(workspace_id, existing.id)
        open_turn = self.session.scalar(
            select(AgentTurnRecord).where(
                AgentTurnRecord.conversation_id == row.id,
                AgentTurnRecord.status.in_(OPEN_TURN_STATUSES),
            )
        )
        if open_turn is not None:
            raise DuplicateTurnError("A turn is already in progress for this conversation.")
        if not payload.harness_scenario and not isinstance(self.provider, UnavailableFoundryProvider):
            self._check_daily_budget()
            with expensive("agent_turn", self.settings):
                return self._start_turn(workspace_id, row, payload)
        return self._start_turn(workspace_id, row, payload)

    def _submitted_turn(self, conversation_id: str, idempotency_key: str | None) -> AgentTurnRecord | None:
        if not idempotency_key:
            return None
        return self.session.scalar(
            select(AgentTurnRecord).where(
                AgentTurnRecord.conversation_id == conversation_id,
                AgentTurnRecord.idempotency_key == idempotency_key,
            )
        )

    def _check_daily_budget(self) -> None:
        """Counted in the database, so it survives restarts and covers every workspace."""
        used = self.session.scalar(
            select(func.count()).select_from(AgentTurnRecord).where(
                AgentTurnRecord.provider_mode == "foundry",
                AgentTurnRecord.started_at > utcnow() - timedelta(days=1),
            )
        )
        if int(used or 0) >= self.settings.agent_max_turns_per_day:
            raise LimitExceeded("The daily agent turn limit was reached. No request was sent to Foundry.")

    def _start_turn(self, workspace_id: str, row: ConversationRecord, payload: TurnCreateRequest) -> AgentTurn:
        conversation_id = row.id
        context = self.resolve_context(
            workspace_id,
            ContextResolveRequest(active_module=payload.active_module, resource=payload.resource),
        )
        user_message = ConversationMessageRecord(
            id=str(uuid4()),
            workspace_id=row.workspace_id,
            conversation_id=row.id,
            role="user",
            content=payload.content,
            delivery_status="stored",
        )
        self.session.add(user_message)
        self.session.flush()
        if row.title == "New conversation":
            row.title = payload.content[:80]
        provider_mode = "development_harness" if payload.harness_scenario else "foundry_unavailable"
        turn = AgentTurnRecord(
            id=str(uuid4()),
            workspace_id=row.workspace_id,
            conversation_id=row.id,
            user_message_id=user_message.id,
            context_snapshot_json=context.model_dump(mode="json"),
            provider_mode=provider_mode,
            status="awaiting_provider",
            harness_scenario=payload.harness_scenario,
            idempotency_key=payload.idempotency_key,
        )
        self.session.add(turn)
        try:
            self.session.flush()
        except IntegrityError:
            # The unique indexes settle two submissions that passed the checks above together.
            self.session.rollback()
            existing = self._submitted_turn(conversation_id, payload.idempotency_key)
            if existing is not None:
                return self.get_turn(workspace_id, existing.id)
            raise DuplicateTurnError("A turn is already in progress for this conversation.") from None
        user_message.turn_id = turn.id
        self._event(turn, 1, "context_prepared", status="ok", metadata={"module": payload.active_module})
        if payload.harness_scenario:
            self._run_harness(turn, payload.harness_scenario, context)
        elif not isinstance(self.provider, UnavailableFoundryProvider):
            self._run_foundry(turn, row, payload.content)
        else:
            self._event(turn, 2, "provider_request_initiated", status="unavailable", metadata={"provider": "microsoft-foundry"})
            self._event(turn, 3, "provider_unavailable", status="unavailable", metadata={"reason": "not_configured"})
            turn.status = "unavailable"
            turn.error_code = "foundry_not_configured"
            turn.error_detail = FOUNDRY_UNAVAILABLE_DETAIL
            turn.completed_at = utcnow()
            turn.provider_mode = "foundry_unavailable"
        row.updated_at = utcnow()
        row.provider_mode = turn.provider_mode
        self.session.flush()
        return self.get_turn(workspace_id, turn.id)

    def get_turn(self, workspace_id: str, turn_id: str) -> AgentTurn:
        workspace = self.workspaces.get(workspace_id)
        turn = self.session.get(AgentTurnRecord, turn_id)
        if turn is None or turn.workspace_id != workspace.id:
            raise TurnNotFound("Turn is not available in this workspace.")
        conversation = self.session.get(ConversationRecord, turn.conversation_id)
        if conversation is None or conversation.owner_identity != self.workspaces.identity.id:
            raise TurnNotFound("Turn is not available in this workspace.")
        events = list(
            self.session.scalars(
                select(AgentExecutionEventRecord)
                .where(AgentExecutionEventRecord.turn_id == turn.id)
                .order_by(AgentExecutionEventRecord.sequence.asc())
            )
        )
        return AgentTurn(
            id=turn.id,
            conversation_id=turn.conversation_id,
            user_message_id=turn.user_message_id,
            provider_mode=turn.provider_mode,  # type: ignore[arg-type]
            status=turn.status,  # type: ignore[arg-type]
            harness_scenario=turn.harness_scenario,
            started_at=turn.started_at,
            completed_at=turn.completed_at,
            error_code=turn.error_code,
            error_detail=turn.error_detail,
            context=AssembledContext.model_validate(turn.context_snapshot_json),
            events=[self._event_schema(item) for item in events],
            demonstration=turn.provider_mode == "development_harness",
            evidence_references=[EvidenceReference.model_validate(item) for item in (turn.evidence_json or [])],
        )

    def list_events(self, workspace_id: str, turn_id: str) -> list[ExecutionEvent]:
        return self.get_turn(workspace_id, turn_id).events

    def _run_foundry(self, turn: AgentTurnRecord, row: ConversationRecord, content: str) -> None:
        turn.status = "processing"
        turn.provider_mode = "foundry"
        sequence = 2
        self._event(turn, sequence, "provider_request_initiated", status="ok", metadata={"provider": "microsoft-foundry"})
        sequence += 1
        # Store the turn before calling out: a crash stays visible and no database lock spans the call.
        self.session.commit()
        started = monotonic()
        retrieved = _selected_evidence(turn.context_snapshot_json)
        persisted_provider_events = 0

        def persist_provider_event(item: dict) -> None:
            nonlocal sequence, persisted_provider_events
            event_type = item.get("event_type") or "provider_event"
            if event_type == "assistant_response_received":
                return
            self._event(
                turn,
                sequence,
                event_type,
                status=item.get("status") or "ok",
                tool_name=item.get("tool_name"),
                metadata=item.get("metadata") or {},
            )
            sequence += 1
            persisted_provider_events += 1
            self.session.commit()

        def execute_tool(name: str, arguments: dict) -> dict:
            nonlocal sequence
            self._event(turn, sequence, "tool_execution_started", tool_name=name, status="ok")
            sequence += 1
            self.session.commit()
            tool_started = monotonic()
            try:
                result = self.tools.execute(turn.workspace_id, name, arguments)
            except WorkspaceError as exc:
                # Answer the call with the failure. Leaving it open would break the native conversation.
                self.session.rollback()
                result = self.tools.failed(name, exc.code, exc.message)
            log_event(
                logger,
                "tool_call",
                tool=name,
                workspace_id=turn.workspace_id,
                turn_id=turn.id,
                outcome=result.status,
                error=result.error_code,
                duration_ms=round((monotonic() - tool_started) * 1000),
            )
            self._event(
                turn,
                sequence,
                "tool_execution_completed",
                tool_name=name,
                status=result.status,
                metadata={"execution_id": result.execution_id, "truncated": result.truncated, "error_code": result.error_code},
            )
            sequence += 1
            if result.evidence_references:
                retrieved.extend(result.evidence_references)
                self._event(
                    turn,
                    sequence,
                    "evidence_retrieved",
                    tool_name=name,
                    status="ok",
                    metadata={"references": [item.model_dump(mode="json") for item in result.evidence_references[:8]]},
                )
                sequence += 1
            payload = result.model_dump(mode="json")
            payload["cite_as"] = [item.id for item in result.evidence_references if item.id]
            self.session.commit()
            return payload

        context = AssembledContext.model_validate(turn.context_snapshot_json)
        execute = execute_tool if self.settings.foundry_tools_enabled else None
        execute_kwargs: dict = {}
        if execute is not None:
            execute_kwargs["execute_tool"] = execute
        request = AgentTurnRequest(
            conversation_id=row.id,
            user_message=content,
            context=context.model_dump(mode="json"),
            external_conversation_ref=row.external_conversation_ref,
            external_response_ref=row.external_response_ref,
        )
        try:
            outcome = self.provider.execute_turn(request, emit_event=persist_provider_event, **execute_kwargs)
        except Exception:
            # Provider errors arrive as outcomes, so this is a defect. Close the turn or it blocks the conversation.
            logger.exception("agent_turn_crashed")
            self.session.rollback()
            outcome = AgentTurnOutcome(
                status="failed", error_code="turn_interrupted", error_detail="The turn stopped unexpectedly. No answer was recorded."
            )
        if persisted_provider_events == 0:
            for item in outcome.events:
                persist_provider_event(item)
        if outcome.external_conversation_ref:
            row.external_conversation_ref = outcome.external_conversation_ref
        if outcome.external_response_ref:
            row.external_response_ref = outcome.external_response_ref
        turn.evidence_json = [item.model_dump(mode="json") for item in retrieved]
        if outcome.status == "completed" and outcome.assistant_content:
            cleaned, citations = parse_and_validate_citations(outcome.assistant_content, retrieved)
            self.session.add(ConversationMessageRecord(
                id=str(uuid4()), workspace_id=turn.workspace_id, conversation_id=row.id,
                role="assistant", content=cleaned, delivery_status="stored", turn_id=turn.id,
                citations_json=[item.model_dump(mode="json") for item in citations],
            ))
            turn.status = "completed"
            self._event(turn, sequence, "assistant_response_received", status="ok", metadata={"demonstration": False, "citation_count": len(citations)})
        else:
            turn.status = "failed"
            turn.error_code = outcome.error_code or "foundry_invocation_failed"
            turn.error_detail = outcome.error_detail or "No completed Foundry response was received."
            # An unanswered call or a lost response would make every later turn fail as well.
            if row.external_conversation_ref and turn.error_code not in RESUMABLE_FAILURES and (
                turn.error_code in {"foundry_conversation_stale", "foundry_timeout", "foundry_turn_deadline", "turn_interrupted"}
                or any(item.get("event_type") == "function_requested" for item in outcome.events)
            ):
                row.external_conversation_ref = None
                row.external_response_ref = None
                self._event(turn, sequence, "foundry_conversation_reset", status="ok")
                sequence += 1
            self._event(turn, sequence, "execution_failed", status="failed", metadata={"error_code": turn.error_code})
        turn.completed_at = utcnow()
        log_event(
            logger,
            "agent_turn",
            level=logging.INFO if turn.status == "completed" else logging.WARNING,
            provider="microsoft-foundry",
            workspace_id=turn.workspace_id,
            turn_id=turn.id,
            outcome=turn.status,
            error=turn.error_code,
            duration_ms=round((monotonic() - started) * 1000),
        )

    def _close_interrupted(self, conversation_id: str) -> None:
        """A turn whose process died can never finish; record that instead of blocking the conversation."""
        cutoff = utcnow() - timedelta(seconds=self.settings.agent_max_turn_seconds + INTERRUPTED_GRACE_SECONDS)
        abandoned = self.session.scalars(
            select(AgentTurnRecord).where(
                AgentTurnRecord.conversation_id == conversation_id,
                AgentTurnRecord.status.in_(OPEN_TURN_STATUSES),
                AgentTurnRecord.started_at < cutoff,
            )
        )
        for turn in abandoned:
            turn.status = "failed"
            turn.error_code = "turn_interrupted"
            turn.error_detail = "The application stopped before this turn finished. No answer was recorded."
            turn.completed_at = utcnow()
            conversation = self.session.get(ConversationRecord, conversation_id)
            conversation.external_conversation_ref = None
            conversation.external_response_ref = None
            self.session.flush()

    def _run_harness(self, turn: AgentTurnRecord, scenario: str, context: AssembledContext) -> None:
        sequence = 2
        self._event(
            turn,
            sequence,
            "provider_request_initiated",
            status="ok",
            metadata={"provider": "development_harness", "labelled": "Integration demonstration"},
        )
        sequence += 1
        turn.status = "processing"
        turn.provider_mode = "development_harness"
        if scenario == "provider_unavailable":
            self._event(turn, sequence, "provider_unavailable", status="unavailable", metadata={"scenario": scenario})
            turn.status = "unavailable"
            turn.error_code = "harness_provider_unavailable"
            turn.error_detail = "Demonstration scenario returned a controlled provider-unavailable error."
            turn.completed_at = utcnow()
            return
        tools: list[tuple[str, dict]]
        if scenario == "horizon_metric":
            metrics = self.intelligence.list_metrics(turn.workspace_id)
            match = next((item for item in metrics if item.slug == "total-booking-records"), None)
            if match is None:
                turn.status = "failed"
                turn.error_code = "harness_metric_missing"
                turn.error_detail = "Horizon booking metric is not published in this workspace."
                turn.completed_at = utcnow()
                self._event(turn, sequence, "execution_failed", status="failed")
                return
            tools = [
                ("list_business_metrics", {}),
                ("query_metric", {"metric_id": match.id, "ontology_revision_id": match.ontology_revision_id}),
            ]
        elif scenario == "retailsur_investigation":
            listed = self.investigations.list_investigations(turn.workspace_id)
            coverage = next((item for item in listed.investigations if "coverage" in item.title.lower()), None)
            if coverage is None:
                turn.status = "failed"
                turn.error_code = "harness_investigation_missing"
                turn.error_detail = "RetailSur coverage investigation is not available in this workspace."
                turn.completed_at = utcnow()
                self._event(turn, sequence, "execution_failed", status="failed")
                return
            tools = [
                ("get_investigation_context", {"investigation_id": coverage.id}),
                ("list_investigation_evidence", {"investigation_id": coverage.id}),
            ]
        else:
            raise InvalidAgentRequest("Unknown harness scenario.")
        citations: list[dict] = []
        summaries: list[str] = []
        for tool_name, arguments in tools:
            self._event(turn, sequence, "tool_requested", tool_name=tool_name, status="ok")
            sequence += 1
            self._event(turn, sequence, "tool_execution_started", tool_name=tool_name, status="ok")
            sequence += 1
            result = self.tools.execute(turn.workspace_id, tool_name, arguments)
            self._event(
                turn,
                sequence,
                "tool_execution_completed",
                tool_name=tool_name,
                status=result.status,
                metadata={"execution_id": result.execution_id, "truncated": result.truncated},
            )
            sequence += 1
            if result.evidence_references:
                self._event(
                    turn,
                    sequence,
                    "evidence_retrieved",
                    tool_name=tool_name,
                    status="ok",
                    metadata={
                        "references": [item.model_dump(mode="json") for item in result.evidence_references[:8]],
                    },
                )
                sequence += 1
                citations.extend(item.model_dump(mode="json") for item in result.evidence_references)
            summaries.append(self._summarize_tool(result))
        cite_ids = [item.get("id") for item in citations if item.get("id")]
        cite_line = " ".join(f"[cite:{item}]" for item in cite_ids[:4])
        content = (
            "INTEGRATION DEMONSTRATION — not a Microsoft Foundry response.\n"
            + "\n".join(summaries)
            + "\nEvidence citations are application-verified tool results. "
            + cite_line
        )
        cleaned, parsed = parse_and_validate_citations(content, [EvidenceReference.model_validate(item) for item in citations])
        assistant = ConversationMessageRecord(
            id=str(uuid4()),
            workspace_id=turn.workspace_id,
            conversation_id=turn.conversation_id,
            role="assistant",
            content=cleaned,
            delivery_status="stored",
            turn_id=turn.id,
            citations_json=[item.model_dump(mode="json") for item in parsed],
        )
        turn.evidence_json = citations
        self.session.add(assistant)
        self._event(
            turn,
            sequence,
            "assistant_response_received",
            status="ok",
            metadata={"demonstration": True, "citation_count": len(citations)},
        )
        turn.status = "completed"
        turn.completed_at = utcnow()

    def _summarize_tool(self, result: ToolResult) -> str:
        data = result.data
        if result.tool_name == "query_metric":
            return (
                f"{result.tool_name}: {data.get('metric_name')} = {data.get('value')} "
                f"({data.get('status')}, revision {data.get('ontology_revision_id')})."
            )
        if result.tool_name == "get_investigation_context":
            return (
                f"{result.tool_name}: {data.get('investigation_reference')} "
                f"evidence {data.get('evidence_included_count')}/{data.get('evidence_total_count')}."
            )
        if result.tool_name == "list_investigation_evidence":
            return f"{result.tool_name}: {data.get('included')} of {data.get('total')} evidence items."
        if result.tool_name == "list_business_metrics":
            return f"{result.tool_name}: {data.get('total')} published metrics."
        return f"{result.tool_name}: {result.status}."

    def _owned(self, workspace_id: str, conversation_id: str) -> ConversationRecord:
        workspace = self.workspaces.get(workspace_id)
        row = self.session.get(ConversationRecord, conversation_id)
        if row is None or row.workspace_id != workspace.id:
            raise ConversationNotFound("Conversation is not available in this workspace.")
        if row.owner_identity != self.workspaces.identity.id:
            raise ConversationNotFound("Conversation is not available in this workspace.")
        self._close_interrupted(row.id)
        return row

    def _summary(self, row: ConversationRecord) -> ConversationSummary:
        count = int(
            self.session.scalar(
                select(func.count()).select_from(ConversationMessageRecord).where(
                    ConversationMessageRecord.conversation_id == row.id
                )
            )
            or 0
        )
        return ConversationSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            owner_identity=row.owner_identity,
            title=row.title,
            status="archived" if row.archived_at else "active",
            provider_mode=row.provider_mode,  # type: ignore[arg-type]
            external_conversation_ref=row.external_conversation_ref,
            created_at=row.created_at,
            updated_at=row.updated_at,
            archived_at=row.archived_at,
            message_count=count,
        )

    def _message(self, row: ConversationMessageRecord) -> ConversationMessage:
        demonstration = False
        if row.turn_id:
            turn = self.session.get(AgentTurnRecord, row.turn_id)
            demonstration = bool(turn and turn.provider_mode == "development_harness" and row.role == "assistant")
        citations = [MessageCitation.model_validate(item) for item in (row.citations_json or [])]
        return ConversationMessage(
            id=row.id,
            conversation_id=row.conversation_id,
            role=row.role,  # type: ignore[arg-type]
            content=row.content,
            delivery_status=row.delivery_status,
            turn_id=row.turn_id,
            created_at=row.created_at,
            demonstration=demonstration,
            citations=citations,
        )

    def _event(
        self,
        turn: AgentTurnRecord,
        sequence: int,
        event_type: str,
        *,
        status: str,
        tool_name: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        self.session.add(
            AgentExecutionEventRecord(
                id=str(uuid4()),
                workspace_id=turn.workspace_id,
                turn_id=turn.id,
                sequence=sequence,
                event_type=event_type,
                tool_name=tool_name,
                status=status,
                metadata_json=metadata or {},
            )
        )

    def _event_schema(self, row: AgentExecutionEventRecord) -> ExecutionEvent:
        return ExecutionEvent(
            id=row.id,
            turn_id=row.turn_id,
            sequence=row.sequence,
            event_type=row.event_type,
            tool_name=row.tool_name,
            status=row.status,
            metadata=row.metadata_json or {},
            created_at=row.created_at,
        )

