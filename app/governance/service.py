from __future__ import annotations

import hashlib
import json
from typing import Any, Optional
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.db.models import (
    ActionProposalRecord,
    AgentExecutionEventRecord,
    AgentTurnRecord,
    ConversationRecord,
    EvidenceItemRecord,
    FollowUpRecord,
    GovernanceAuditRecord,
    InvestigationRecord,
    PipelineDefinitionRecord,
    WorkspaceConnectionRecord,
    utcnow,
)
from app.governance.errors import (
    ActionNotFound,
    ApprovalIntegrityError,
    ExecutionBlocked,
    InvalidProposal,
    InvalidProposalTransition,
    ProposalNotFound,
)
from app.governance.policy import evaluate_policy
from app.governance.registry import ACTIONS, get_action, parse_payload
from app.governance.schemas import (
    ActionDefinition,
    EvidenceRef,
    GovernanceAuditEvent,
    GovernanceOverview,
    OriginClaim,
    PolicyCheck,
    PolicyDecision,
    ProposalCreateRequest,
    ProposalDecisionRequest,
    ProposalDetail,
    ProposalListResponse,
    ProposalPatchRequest,
    ProposalSummary,
    ValidationResult,
)
from app.investigations.schemas import FollowUpWriteRequest
from app.investigations.service import InvestigationService
from app.security.local_identity import ROLE_RANK
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceForbidden
from app.workspaces.schemas import WorkspaceConfiguration, WorkspaceDetail
from app.workspaces.service import WorkspaceService

TRANSITIONS: dict[str, set[str]] = {
    "draft": {"pending_approval", "cancelled", "blocked"},
    "pending_approval": {"approved", "rejected", "cancelled", "blocked"},
    "approved": set(),
    "rejected": set(),
    "cancelled": set(),
    "blocked": {"cancelled"},
}


def canonical_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class GovernanceService:
    def __init__(
        self,
        session: Session,
        workspaces: WorkspaceService,
        investigations: InvestigationService,
    ) -> None:
        self.session = session
        self.workspaces = workspaces
        self.investigations = investigations

    def list_actions(self, workspace_id: str) -> list[ActionDefinition]:
        workspace = self._member(workspace_id)
        connections = self._connection_snapshots(workspace.id)
        allowlist = self._allowlist(workspace)
        return [self._action_definition(item, allowlist, connections) for item in ACTIONS]

    def get_action_definition(self, workspace_id: str, action_id: str) -> ActionDefinition:
        workspace = self._member(workspace_id)
        action = get_action(action_id)
        return self._action_definition(action, self._allowlist(workspace), self._connection_snapshots(workspace.id))

    def evaluate(self, workspace_id: str, action_id: str) -> PolicyDecision:
        workspace = self._member(workspace_id)
        action = get_action(action_id)
        return evaluate_policy(
            action,
            workspace_enabled_actions=self._allowlist(workspace),
            matching_connections=self._connection_snapshots(workspace.id),
        )

    def overview(self, workspace_id: str) -> GovernanceOverview:
        workspace = self._member(workspace_id)
        pending = self._count(workspace.id, "pending_approval")
        blocked = self._count(workspace.id, "blocked")
        decisions = [
            self._summary(row)
            for row in self.session.scalars(
                select(ActionProposalRecord)
                .where(
                    ActionProposalRecord.workspace_id == workspace.id,
                    ActionProposalRecord.status.in_(("approved", "rejected")),
                )
                .order_by(ActionProposalRecord.decided_at.desc())
                .limit(8)
            )
        ]
        restrictions: list[str] = []
        connections = self._connection_snapshots(workspace.id)
        if not any(
            conn.get("enabled") and "operations_observe" in (conn.get("capabilities") or []) for conn in connections
        ):
            restrictions.append("No enabled connection provides operations observation. External pipeline requests stay blocked.")
        if not any(conn.get("provider_type") == "data_factory" and conn.get("enabled") for conn in connections):
            restrictions.append("No Data Factory connection is enabled. Azure pipeline execution cannot run from this app.")
        return GovernanceOverview(
            pending_count=pending,
            blocked_count=blocked,
            recent_decisions=decisions,
            enabled_actions=[item for item in self.list_actions(workspace.id) if item.enabled and item.policy.can_propose],
            connection_restrictions=restrictions,
            recent_activity=self.list_audit(workspace.id, limit=12),
        )

    def list_proposals(
        self,
        workspace_id: str,
        *,
        status: str = "",
        action_id: str = "",
        risk: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> ProposalListResponse:
        workspace = self._member(workspace_id)
        stmt = select(ActionProposalRecord).where(ActionProposalRecord.workspace_id == workspace.id)
        if status:
            stmt = stmt.where(ActionProposalRecord.status == status)
        if action_id:
            stmt = stmt.where(ActionProposalRecord.action_id == action_id)
        if risk:
            stmt = stmt.where(ActionProposalRecord.risk == risk)
        rows = list(self.session.scalars(stmt.order_by(ActionProposalRecord.updated_at.desc())))
        sliced = rows[offset : offset + limit]
        return ProposalListResponse(proposals=[self._summary(row) for row in sliced], total=len(rows))

    def get_proposal(self, workspace_id: str, proposal_id: str) -> ProposalDetail:
        workspace = self._member(workspace_id)
        return self._detail(self._get(workspace.id, proposal_id), workspace)

    def create_proposal(
        self,
        workspace_id: str,
        payload: ProposalCreateRequest,
        *,
        seed_key: str | None = None,
        demonstration: bool = False,
    ) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        action = get_action(payload.action_id)
        parsed = self._parse(action.id, payload.payload)
        origin, origin_ref = self._resolve_origin(workspace.id, payload.origin)
        evidence = self._resolve_evidence(workspace.id, payload.evidence)
        connection_id, provider_type = self._resolve_connection(workspace.id, payload.connection_id, parsed)
        policy = evaluate_policy(
            action,
            workspace_enabled_actions=self._allowlist(workspace),
            matching_connections=self._connection_snapshots(workspace.id),
        )
        status = "draft" if policy.can_propose else "blocked"
        record = ActionProposalRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            action_id=action.id,
            action_version=action.version,
            origin=origin,
            origin_ref_json=origin_ref,
            payload_json=parsed,
            payload_hash=canonical_hash(parsed),
            revision=1,
            justification=payload.justification,
            evidence_refs_json=[item.model_dump(mode="json") for item in evidence],
            requester_id=self.workspaces.identity.id,
            risk=action.risk,
            policy_json=policy.model_dump(mode="json"),
            provider_type=provider_type,
            connection_id=connection_id,
            status=status,
            seed_key=seed_key,
            demonstration=demonstration or workspace.kind == "synthetic",
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        self.session.add(record)
        self.session.flush()
        self._audit(
            record,
            "proposal_created",
            "ok" if status == "draft" else "blocked",
            "Proposal recorded." if status == "draft" else "Proposal blocked by policy.",
            {"origin": origin, "status": status},
        )
        if status == "blocked":
            self._audit(record, "blocked", "blocked", "Policy denied proposal.", {"restrictions": policy.restrictions})
        self.session.flush()
        return self._detail(record, workspace)

    def patch_proposal(self, workspace_id: str, proposal_id: str, payload: ProposalPatchRequest) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        if record.status != "draft":
            raise InvalidProposalTransition("Only draft proposals can be edited. Approval applies to a frozen payload.")
        changed = False
        if payload.justification is not None:
            record.justification = payload.justification
            changed = True
        if payload.payload is not None:
            parsed = self._parse(record.action_id, payload.payload)
            record.payload_json = parsed
            record.payload_hash = canonical_hash(parsed)
            record.revision += 1
            record.validation_outcome = "none"
            record.validation_json = None
            record.validated_revision = None
            changed = True
        if not changed:
            return self._detail(record, workspace)
        record.policy_json = evaluate_policy(
            get_action(record.action_id),
            workspace_enabled_actions=self._allowlist(workspace),
            matching_connections=self._connection_snapshots(workspace.id),
        ).model_dump(mode="json")
        record.updated_at = utcnow()
        self._audit(record, "payload_revised", "ok", "Proposal revised. Validation must be repeated.", {"revision": record.revision})
        return self._detail(record, workspace)

    def validate(self, workspace_id: str, proposal_id: str) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        if record.status not in {"draft", "pending_approval"}:
            raise InvalidProposalTransition("Validation is only available before a decision.")
        result = self._preflight(workspace, record)
        record.validation_outcome = result.outcome
        record.validation_json = result.model_dump(mode="json")
        record.validated_revision = record.revision
        record.updated_at = utcnow()
        self._audit(
            record,
            "validated" if result.outcome != "blocked" else "validation_blocked",
            result.outcome,
            f"Preflight outcome: {result.outcome.replace('_', ' ')}.",
            {"revision": record.revision},
        )
        if result.outcome == "blocked" and record.status == "draft":
            self._transition(record, "blocked")
            self._audit(record, "blocked", "blocked", "Proposal blocked after validation.", {})
        return self._detail(record, workspace)

    def submit(self, workspace_id: str, proposal_id: str) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        if record.status != "draft":
            raise InvalidProposalTransition("Only draft proposals can be submitted for approval.")
        if record.validated_revision != record.revision:
            raise InvalidProposal("Validate the current payload before requesting approval.")
        policy = PolicyDecision.model_validate(record.policy_json)
        if not policy.can_propose or record.validation_outcome in {"blocked", "unsupported", "none"}:
            raise InvalidProposal("Policy or validation does not allow submission.")
        record.submitted_revision = record.revision
        record.submitted_payload_hash = record.payload_hash
        self._transition(record, "pending_approval")
        self._audit(record, "submitted", "ok", "Submitted for approval.", {"revision": record.revision})
        return self._detail(record, workspace)

    def approve(self, workspace_id: str, proposal_id: str, payload: ProposalDecisionRequest) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        self._assert_review_integrity(record, payload)
        policy = evaluate_policy(
            get_action(record.action_id),
            workspace_enabled_actions=self._allowlist(workspace),
            matching_connections=self._connection_snapshots(workspace.id),
        )
        record.policy_json = policy.model_dump(mode="json")
        if not policy.can_approve:
            raise ExecutionBlocked("Policy does not allow approval of this action.")
        if record.status == "approved":
            raise ApprovalIntegrityError("Proposal is already approved.")
        self._transition(record, "approved")
        record.decision_rationale = payload.rationale
        record.decided_by = self.workspaces.identity.id
        record.decided_at = utcnow()
        self._audit(
            record,
            "approved",
            "ok",
            "Proposal approved. Approval does not execute Azure resources.",
            {"revision": record.revision, "payload_hash": record.payload_hash},
        )
        return self._detail(record, workspace)

    def reject(self, workspace_id: str, proposal_id: str, payload: ProposalDecisionRequest) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        self._assert_review_integrity(record, payload)
        if record.status == "rejected":
            raise ApprovalIntegrityError("Proposal is already rejected.")
        self._transition(record, "rejected")
        record.decision_rationale = payload.rationale
        record.decided_by = self.workspaces.identity.id
        record.decided_at = utcnow()
        self._audit(record, "rejected", "ok", "Proposal rejected.", {"revision": record.revision})
        return self._detail(record, workspace)

    def cancel(self, workspace_id: str, proposal_id: str) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        self._transition(record, "cancelled")
        record.updated_at = utcnow()
        self._audit(record, "cancelled", "ok", "Proposal cancelled.", {"from": "lifecycle"})
        return self._detail(record, workspace)

    def execute(self, workspace_id: str, proposal_id: str) -> ProposalDetail:
        workspace = self._editor(workspace_id)
        record = self._get(workspace.id, proposal_id)
        if record.status != "approved":
            raise InvalidProposalTransition("Only approved proposals can execute.")
        if record.execution_outcome == "executed":
            raise ApprovalIntegrityError("Proposal already executed.")
        action = get_action(record.action_id)
        policy = evaluate_policy(
            action,
            workspace_enabled_actions=self._allowlist(workspace),
            matching_connections=self._connection_snapshots(workspace.id),
        )
        if not policy.can_execute or action.execution_category != "application_local":
            record.execution_outcome = "failed"
            self._audit(record, "execution_blocked", "blocked", "External execution is not available.", {})
            self.session.commit()  # keep the audit event; the raised error rolls back the request
            raise ExecutionBlocked("This action cannot execute. Azure mutations are not started by Cortex Aion.")
        # Claimed in the same transaction as the effect, so two requests cannot both execute.
        claimed = self.session.execute(
            update(ActionProposalRecord)
            .where(
                ActionProposalRecord.id == record.id,
                or_(ActionProposalRecord.execution_outcome.is_(None), ActionProposalRecord.execution_outcome != "executed"),
            )
            .values(execution_outcome="executed")
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount != 1:
            raise ApprovalIntegrityError("Proposal already executed.")
        try:
            follow_up = self._execute_follow_up(workspace.id, record)
        except Exception as exc:
            self.session.rollback()
            record.execution_outcome = "failed"
            record.updated_at = utcnow()
            self._audit(record, "executed", "failed", "Local execution failed.", {"error": type(exc).__name__})
            self.session.commit()
            raise
        record.execution_outcome = "executed"
        record.executed_resource_id = follow_up.id
        record.updated_at = utcnow()
        self._audit(record, "executed", "ok", "Local follow-up recorded after approval.", {"follow_up_id": follow_up.id})
        return self._detail(record, workspace)

    def list_audit(
        self, workspace_id: str, *, proposal_id: str | None = None, limit: int = 50, offset: int = 0
    ) -> list[GovernanceAuditEvent]:
        workspace = self._member(workspace_id)
        stmt = select(GovernanceAuditRecord).where(GovernanceAuditRecord.workspace_id == workspace.id)
        if proposal_id:
            self._get(workspace.id, proposal_id)
            stmt = stmt.where(GovernanceAuditRecord.proposal_id == proposal_id)
        rows = self.session.scalars(stmt.order_by(GovernanceAuditRecord.created_at.desc()).offset(offset).limit(limit))
        return [self._audit_schema(item) for item in rows]

    def _preflight(self, workspace: WorkspaceDetail, record: ActionProposalRecord) -> ValidationResult:
        action = get_action(record.action_id)
        checks: list[PolicyCheck] = []
        notes: list[str] = []
        try:
            parsed = parse_payload(action, record.payload_json)
            checks.append(PolicyCheck(code="schema", passed=True, detail="Payload matches the registered input schema."))
        except (ValidationError, InvalidProposal) as exc:
            return ValidationResult(
                outcome="blocked",
                eligible_for_approval=False,
                eligible_for_execution=False,
                checks=[PolicyCheck(code="schema", passed=False, detail=str(exc)[:240])],
                notes=["Payload failed schema validation."],
            )
        if action.kind == "unsupported" or not action.enabled:
            return ValidationResult(
                outcome="unsupported",
                eligible_for_approval=False,
                eligible_for_execution=False,
                checks=[PolicyCheck(code="supported", passed=False, detail="Action is unsupported.")],
            )
        policy = evaluate_policy(
            action,
            workspace_enabled_actions=self._allowlist(workspace),
            matching_connections=self._connection_snapshots(workspace.id),
        )
        record.policy_json = policy.model_dump(mode="json")
        checks.extend(policy.checks)
        if action.id == "investigation.follow_up":
            investigation = self.session.get(InvestigationRecord, parsed["investigation_id"])
            exists = investigation is not None and investigation.workspace_id == workspace.id
            checks.append(
                PolicyCheck(
                    code="investigation",
                    passed=exists,
                    detail="Investigation is in this workspace." if exists else "Investigation is missing or belongs to another workspace.",
                )
            )
            if not exists:
                return ValidationResult(outcome="blocked", eligible_for_approval=False, eligible_for_execution=False, checks=checks)
            outcome: str = "validated_local"
            notes.append("Local validation only. Execution creates an investigation follow-up after approval.")
        elif action.id == "pipeline.rerun_request":
            pipeline = self.session.get(PipelineDefinitionRecord, parsed["pipeline_id"])
            exists = pipeline is not None and pipeline.workspace_id == workspace.id
            checks.append(
                PolicyCheck(
                    code="pipeline",
                    passed=exists,
                    detail="Pipeline is registered in this workspace." if exists else "Pipeline is missing or belongs to another workspace.",
                )
            )
            if not exists:
                return ValidationResult(outcome="blocked", eligible_for_approval=False, eligible_for_execution=False, checks=checks)
            if parsed.get("connection_id"):
                connection = self.session.get(WorkspaceConnectionRecord, parsed["connection_id"])
                conn_ok = connection is not None and connection.workspace_id == workspace.id
                checks.append(
                    PolicyCheck(
                        code="named_connection",
                        passed=conn_ok,
                        detail="Named connection is in this workspace." if conn_ok else "Connection is missing or cross-workspace.",
                    )
                )
                if not conn_ok:
                    return ValidationResult(outcome="blocked", eligible_for_approval=False, eligible_for_execution=False, checks=checks)
            outcome = "external_verification_required"
            notes.append("Azure-side verification is required and was not performed. This app will not start the pipeline.")
        else:
            outcome = "unsupported"
        if not policy.can_propose:
            outcome = "blocked"
        eligible_approval = outcome in {"validated_local", "external_verification_required"} and policy.can_approve
        return ValidationResult(
            outcome=outcome,  # type: ignore[arg-type]
            eligible_for_approval=eligible_approval,
            eligible_for_execution=policy.can_execute and outcome == "validated_local",
            checks=checks,
            notes=notes,
        )

    def _execute_follow_up(self, workspace_id: str, record: ActionProposalRecord) -> FollowUpRecord:
        payload = FollowUpWriteRequest.model_validate(
            {
                "description": record.payload_json["description"],
                "assigned_identity": record.payload_json.get("assigned_identity"),
                "due_date": record.payload_json.get("due_date"),
                "decision_id": record.payload_json.get("decision_id"),
            }
        )
        created = self.investigations.add_follow_up(
            workspace_id,
            record.payload_json["investigation_id"],
            payload,
            demonstration=record.demonstration,
        )
        follow_up = self.session.get(FollowUpRecord, created.id)
        if follow_up is None:
            raise ExecutionBlocked("Follow-up was not persisted.")
        return follow_up

    def _parse(self, action_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return parse_payload(get_action(action_id), payload)
        except ValidationError as exc:
            raise InvalidProposal(exc.errors()[0].get("msg", "Invalid payload")) from exc
        except ActionNotFound:
            raise

    def _resolve_origin(self, workspace_id: str, claim: OriginClaim) -> tuple[str, dict[str, Any]]:
        ref: dict[str, Any] = {}
        if claim.investigation_id:
            investigation = self.session.get(InvestigationRecord, claim.investigation_id)
            if investigation is None or investigation.workspace_id != workspace_id:
                raise InvalidProposal("Origin investigation is not in this workspace.")
            ref["investigation_id"] = investigation.id
        if claim.conversation_id:
            conversation = self.session.get(ConversationRecord, claim.conversation_id)
            if conversation is None or conversation.workspace_id != workspace_id:
                raise InvalidProposal("Origin conversation is not in this workspace.")
            if conversation.owner_identity != self.workspaces.identity.id:
                raise InvalidProposal("Origin conversation is not owned by the local identity.")
            ref["conversation_id"] = conversation.id
        if claim.quality_contract_id:
            ref["quality_contract_id"] = claim.quality_contract_id
        if claim.pipeline_id:
            pipeline = self.session.get(PipelineDefinitionRecord, claim.pipeline_id)
            if pipeline is None or pipeline.workspace_id != workspace_id:
                raise InvalidProposal("Origin pipeline is not in this workspace.")
            ref["pipeline_id"] = pipeline.id
        if claim.kind == "agent_event":
            if not claim.event_id or not claim.turn_id:
                raise InvalidProposal("Agent-originated proposals require a persisted execution event.")
            event = self.session.get(AgentExecutionEventRecord, claim.event_id)
            turn = self.session.get(AgentTurnRecord, claim.turn_id)
            if event is None or turn is None or event.workspace_id != workspace_id or turn.workspace_id != workspace_id:
                raise InvalidProposal("Structured agent event was not found in this workspace.")
            owner = self.session.get(ConversationRecord, turn.conversation_id)
            if owner is None or owner.owner_identity != self.workspaces.identity.id:
                raise InvalidProposal("Structured agent event was not found in this workspace.")
            if event.turn_id != turn.id:
                raise InvalidProposal("Agent event does not belong to the claimed turn.")
            ref["event_id"] = event.id
            ref["turn_id"] = turn.id
            return "agent_event", ref
        if claim.conversation_id:
            return "agent_context", ref
        if claim.investigation_id:
            return "investigation", ref
        if claim.kind in {"system"}:
            return "system", ref
        return "user", ref

    def _resolve_evidence(self, workspace_id: str, evidence: list[EvidenceRef]) -> list[EvidenceRef]:
        resolved: list[EvidenceRef] = []
        for item in evidence:
            if item.kind.startswith("investigation") or item.kind == "evidence":
                row = self.session.get(EvidenceItemRecord, item.id)
                if row is None or row.workspace_id != workspace_id:
                    raise InvalidProposal("Evidence reference is not in this workspace.")
            resolved.append(item)
        return resolved

    def _resolve_connection(
        self, workspace_id: str, connection_id: Optional[str], payload: dict[str, Any]
    ) -> tuple[Optional[str], Optional[str]]:
        target = connection_id or payload.get("connection_id")
        if not target:
            return None, None
        row = self.session.get(WorkspaceConnectionRecord, target)
        if row is None or row.workspace_id != workspace_id:
            raise InvalidProposal("Connection is not in this workspace.")
        return row.id, row.provider_type

    def _assert_review_integrity(self, record: ActionProposalRecord, payload: ProposalDecisionRequest) -> None:
        if record.status != "pending_approval":
            raise InvalidProposalTransition("Decisions apply only to proposals pending approval.")
        if record.validated_revision != record.revision:
            raise ApprovalIntegrityError("Payload changed after validation. Re-validate before deciding.")
        if record.submitted_revision != record.revision or record.submitted_payload_hash != record.payload_hash:
            raise ApprovalIntegrityError("Approval must target the submitted revision.")
        if payload.revision != record.revision or payload.payload_hash != record.payload_hash:
            raise ApprovalIntegrityError("Decision does not match the reviewed payload hash and revision.")

    def _transition(self, record: ActionProposalRecord, target: str) -> None:
        allowed = TRANSITIONS.get(record.status, set())
        if target not in allowed:
            raise InvalidProposalTransition(f"Cannot move from {record.status} to {target}.")
        moved = self.session.execute(
            update(ActionProposalRecord)
            .where(ActionProposalRecord.id == record.id, ActionProposalRecord.status == record.status)
            .values(status=target)
            .execution_options(synchronize_session=False)
        )
        if moved.rowcount != 1:
            raise InvalidProposalTransition("This proposal changed while you were deciding. Reload it first.")
        record.status = target
        record.updated_at = utcnow()

    def _get(self, workspace_id: str, proposal_id: str) -> ActionProposalRecord:
        record = self.session.get(ActionProposalRecord, proposal_id)
        if record is None or record.workspace_id != workspace_id:
            raise ProposalNotFound("Proposal was not found in this workspace.")
        return record

    def _count(self, workspace_id: str, status: str) -> int:
        return len(
            list(
                self.session.scalars(
                    select(ActionProposalRecord).where(
                        ActionProposalRecord.workspace_id == workspace_id,
                        ActionProposalRecord.status == status,
                    )
                )
            )
        )

    def _connection_snapshots(self, workspace_id: str) -> list[dict[str, Any]]:
        rows = self.session.scalars(
            select(WorkspaceConnectionRecord).where(WorkspaceConnectionRecord.workspace_id == workspace_id)
        )
        return [
            {
                "id": row.id,
                "enabled": row.enabled,
                "provider_type": row.provider_type,
                "capabilities": row.capabilities_json or [],
            }
            for row in rows
        ]

    def _allowlist(self, workspace: WorkspaceDetail) -> Optional[list[str]]:
        return workspace.configuration.enabled_actions

    def _action_definition(self, action, allowlist, connections) -> ActionDefinition:
        policy = evaluate_policy(action, workspace_enabled_actions=allowlist, matching_connections=connections)
        return ActionDefinition(
            id=action.id,
            version=action.version,
            display_name=action.display_name,
            description=action.description,
            kind=action.kind,
            risk=action.risk,
            execution_category=action.execution_category,
            required_capabilities=list(action.required_capabilities),
            required_provider_types=list(action.required_provider_types),
            requires_approval=action.requires_approval,
            supports_dry_run=action.supports_dry_run,
            enabled=action.enabled,
            input_schema=action.payload_model.model_json_schema(),
            policy=policy,
        )

    def _summary(self, row: ActionProposalRecord) -> ProposalSummary:
        try:
            name = get_action(row.action_id).display_name
        except ActionNotFound:
            name = row.action_id
        return ProposalSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            action_id=row.action_id,
            action_version=row.action_version,
            action_name=name,
            origin=row.origin,
            status=row.status,  # type: ignore[arg-type]
            risk=row.risk,
            requester_id=row.requester_id,
            justification=row.justification,
            validation_outcome=row.validation_outcome,  # type: ignore[arg-type]
            execution_outcome=row.execution_outcome,
            demonstration=row.demonstration,
            created_at=row.created_at,
            updated_at=row.updated_at,
            decided_at=row.decided_at,
        )

    def _detail(self, row: ActionProposalRecord, workspace: WorkspaceDetail) -> ProposalDetail:
        allowed = sorted(TRANSITIONS.get(row.status, set()))
        return ProposalDetail(
            **self._summary(row).model_dump(),
            origin_ref=row.origin_ref_json or {},
            payload=row.payload_json,
            payload_hash=row.payload_hash,
            revision=row.revision,
            submitted_revision=row.submitted_revision,
            submitted_payload_hash=row.submitted_payload_hash,
            evidence=[EvidenceRef.model_validate(item) for item in (row.evidence_refs_json or [])],
            policy=PolicyDecision.model_validate(row.policy_json),
            provider_type=row.provider_type,
            connection_id=row.connection_id,
            validation=row.validation_json,
            validated_revision=row.validated_revision,
            executed_resource_id=row.executed_resource_id,
            decision_rationale=row.decision_rationale,
            decided_by=row.decided_by,
            allowed_transitions=allowed,
        )

    def _audit(
        self,
        record: ActionProposalRecord,
        category: str,
        outcome: str,
        summary: str,
        context: dict[str, Any],
    ) -> None:
        self.session.add(
            GovernanceAuditRecord(
                id=str(uuid4()),
                workspace_id=record.workspace_id,
                proposal_id=record.id,
                actor_id=self.workspaces.identity.id,
                category=category,
                outcome=outcome,
                action_id=record.action_id,
                summary=summary,
                context_json=context,
                created_at=utcnow(),
            )
        )

    def _audit_schema(self, row: GovernanceAuditRecord) -> GovernanceAuditEvent:
        return GovernanceAuditEvent(
            id=row.id,
            workspace_id=row.workspace_id,
            proposal_id=row.proposal_id,
            actor_id=row.actor_id,
            category=row.category,
            outcome=row.outcome,
            action_id=row.action_id,
            summary=row.summary,
            context=row.context_json or {},
            created_at=row.created_at,
        )

    def _member(self, workspace_id: str) -> WorkspaceDetail:
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str) -> WorkspaceDetail:
        workspace = self.workspaces.get(workspace_id)
        if ROLE_RANK.get(workspace.role or "viewer", 0) < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Viewers cannot mutate governance records.")
        if workspace.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        return workspace
