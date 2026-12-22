from __future__ import annotations

from datetime import datetime
import json
from typing import Optional
from uuid import uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import (
    DecisionRecord,
    EvidenceItemRecord,
    FindingRecord,
    FollowUpRecord,
    HypothesisRecord,
    InvestigationActivityRecord,
    InvestigationRecord,
    MembershipRecord,
    utcnow,
)
from app.investigations.errors import (
    DecisionNotFound,
    EvidenceNotFound,
    FollowUpNotFound,
    HypothesisNotFound,
    InvalidInvestigationRequest,
    InvalidLifecycleTransition,
    InvestigationNotFound,
)
from app.investigations.evidence import EvidenceResolver
from app.investigations.reports import report_json, report_markdown
from app.investigations.schemas import (
    ActivityEvent,
    AgentInvestigationContext,
    Decision,
    DecisionWriteRequest,
    EvidenceAttachRequest,
    EvidenceItem,
    Finding,
    FindingWriteRequest,
    FollowUp,
    FollowUpPatchRequest,
    FollowUpWriteRequest,
    Hypothesis,
    HypothesisPatchRequest,
    HypothesisWriteRequest,
    InvestigationCreateRequest,
    InvestigationDetail,
    InvestigationListResponse,
    InvestigationPatchRequest,
    InvestigationSummary,
    TransitionRequest,
)
from app.operations.service import PIPELINE_RUN
from app.security.local_identity import ROLE_RANK
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceForbidden

ALLOWED_TRANSITIONS = {
    "open": {"investigating", "awaiting_evidence", "resolved", "archived"},
    "investigating": {"open", "awaiting_evidence", "resolved", "archived"},
    "awaiting_evidence": {"investigating", "open", "resolved", "archived"},
    "resolved": {"investigating", "archived"},
    "archived": {"investigating"},
}


# What the agent may read of stored evidence. Record contents and written notes are left out: the agent has no
# access to individual records, and notes are untrusted text.
CAPTURED_FIELDS = (
    "metric_name",
    "contract_name",
    "category",
    "severity",
    "status",
    "availability",
    "value",
    "unit",
    "currency",
    "row_count",
    "column_count",
    "missing_value_count",
    "duplicate_row_count",
    "record_count",
    "failed_count",
    "result_count",
    "input_stats",
    "output_stats",
)
WITHHELD_KINDS = {"entity_record", "related_records", "contextual_metric", "manual_note", "documented_source"}
CAPTURED_SERIES = 6
CAPTURED_BYTES = 3_500


def captured_values(items: list[EvidenceItem]) -> dict[str, dict | None]:
    """The figures stored with each piece of evidence, as they were when it was captured. None: withheld or no room."""
    values: dict[str, dict | None] = {}
    room = CAPTURED_BYTES
    for item in items:
        if item.user_provided or item.kind in WITHHELD_KINDS:
            values[item.id] = None
            continue
        found = {name: item.snapshot[name] for name in CAPTURED_FIELDS if item.snapshot.get(name) is not None}
        query = item.snapshot.get("query") or {}
        found.update({name: query[name] for name in ("date_from", "date_to") if query.get(name)})
        series = item.snapshot.get("series") or []
        if series:
            found["series"] = [{"label": point.get("label"), "value": point.get("value")} for point in (series[-CAPTURED_SERIES:] if query.get("time_granularity") else series[:CAPTURED_SERIES])]
            found["series_total"] = item.snapshot.get("original_count") or len(series)
        size = len(json.dumps(found, default=str))
        values[item.id] = found if found and size <= room else None
        room -= size if values[item.id] else 0
    return values


class InvestigationService:
    def __init__(
        self,
        session: Session,
        workspaces,
        intelligence,
        entities,
        datasets,
        operations,
        settings: Settings,
    ) -> None:
        self.session = session
        self.workspaces = workspaces
        self.intelligence = intelligence
        self.entities = entities
        self.datasets = datasets
        self.operations = operations
        self.settings = settings
        self.resolver = EvidenceResolver(self)

    def list_investigations(
        self,
        workspace_id: str,
        *,
        query: str | None = None,
        status: str | None = None,
        category: str | None = None,
        priority: str | None = None,
        owner_identity: str | None = None,
        sort: str = "updated_at",
    ) -> InvestigationListResponse:
        workspace = self._member(workspace_id)
        stmt = select(InvestigationRecord).where(InvestigationRecord.workspace_id == workspace.id)
        if status:
            stmt = stmt.where(InvestigationRecord.status == status)
        if category:
            stmt = stmt.where(InvestigationRecord.category == category)
        if priority:
            stmt = stmt.where(InvestigationRecord.priority == priority)
        if owner_identity:
            stmt = stmt.where(InvestigationRecord.owner_identity == owner_identity)
        if query:
            needle = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    InvestigationRecord.title.ilike(needle),
                    InvestigationRecord.reference.ilike(needle),
                    InvestigationRecord.business_question.ilike(needle),
                )
            )
        order = InvestigationRecord.created_at.desc() if sort == "created_at" else InvestigationRecord.updated_at.desc()
        rows = list(self.session.scalars(stmt.order_by(order)))
        counts = dict(
            self.session.execute(
                select(InvestigationRecord.status, func.count())
                .where(InvestigationRecord.workspace_id == workspace.id)
                .group_by(InvestigationRecord.status)
            ).all()
        )
        open_count = int(counts.get("open", 0) or 0) + int(counts.get("investigating", 0) or 0) + int(
            counts.get("awaiting_evidence", 0) or 0
        )
        return InvestigationListResponse(
            investigations=[self._summary(row) for row in rows],
            total=len(rows) if not any([status, category, priority, owner_identity, query]) else self._count(workspace.id),
            open_count=open_count,
            resolved_count=int(counts.get("resolved", 0) or 0),
        )

    def create(self, workspace_id: str, payload: InvestigationCreateRequest, *, seed_key: str | None = None, demonstration: bool = False) -> InvestigationDetail:
        workspace = self._editor(workspace_id)
        owner = self._optional_member(workspace.id, payload.owner_identity)
        now = utcnow()
        row = InvestigationRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            reference=self._next_reference(workspace.id),
            title=payload.title.strip(),
            description=payload.description,
            business_question=payload.business_question,
            category=payload.category,
            priority=payload.priority,
            status="open",
            owner_identity=owner,
            created_by=self.workspaces.identity.id,
            seed_key=seed_key,
            demonstration=demonstration,
            created_at=now,
            updated_at=now,
        )
        self.session.add(row)
        self.session.flush()
        self._activity(row, "investigation_created", "Investigation created.")
        return self.get(workspace.id, row.id)

    def get(self, workspace_id: str, investigation_id: str) -> InvestigationDetail:
        workspace = self._member(workspace_id)
        row = self._get(workspace.id, investigation_id)
        return self._detail(row)

    def patch(self, workspace_id: str, investigation_id: str, payload: InvestigationPatchRequest) -> InvestigationDetail:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        data = payload.model_dump(exclude_unset=True)
        if "owner_identity" in data:
            data["owner_identity"] = self._optional_member(workspace.id, data["owner_identity"])
        for key, value in data.items():
            setattr(row, key, value)
        row.updated_at = utcnow()
        self._activity(row, "investigation_updated", "Investigation metadata updated.")
        return self._detail(row)

    def transition(self, workspace_id: str, investigation_id: str, payload: TransitionRequest) -> InvestigationDetail:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        target = payload.status
        if target not in ALLOWED_TRANSITIONS.get(row.status, set()):
            raise InvalidLifecycleTransition(f"Cannot move from {row.status} to {target}.")
        if payload.outcome_statement:
            row.outcome_statement = payload.outcome_statement
        if payload.limitations:
            row.limitations = payload.limitations
        if payload.no_decision_reason:
            row.no_decision_reason = payload.no_decision_reason
        if target == "resolved":
            self._assert_resolvable(row)
            row.closed_at = utcnow()
        if target == "investigating" and row.status in {"resolved", "archived"}:
            row.closed_at = None
        if target == "archived":
            row.closed_at = row.closed_at or utcnow()
        previous = row.status
        row.status = target
        row.updated_at = utcnow()
        event = "investigation_reopened" if previous in {"resolved", "archived"} and target == "investigating" else "status_changed"
        if target == "resolved":
            event = "investigation_resolved"
        self._activity(row, event, f"Status changed from {previous} to {target}.")
        return self._detail(row)

    def attach_evidence(self, workspace_id: str, investigation_id: str, payload: EvidenceAttachRequest) -> EvidenceItem:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        resolved = self.resolver.resolve(workspace.id, payload)
        now = utcnow()
        record = EvidenceItemRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            investigation_id=row.id,
            kind=resolved.kind,
            title=resolved.title,
            source_reference=resolved.source_reference,
            provenance=resolved.provenance,
            captured_at=now,
            observed_at=resolved.observed_at,
            evaluated_at=resolved.evaluated_at,
            ontology_revision_id=resolved.ontology_revision_id,
            dataset_version_id=resolved.dataset_version_id,
            snapshot_json=resolved.snapshot,
            limitations_json=resolved.limitations,
            content_hash=resolved.content_hash,
            user_provided=resolved.user_provided,
            source_available=resolved.source_available,
            created_by=self.workspaces.identity.id,
        )
        self.session.add(record)
        row.updated_at = now
        if row.status == "open":
            row.status = "investigating"
        self._activity(row, "evidence_attached", f"Attached {resolved.kind}: {resolved.title[:80]}", "evidence", record.id)
        self.session.flush()
        return self._evidence_schema(record, workspace.slug)

    def list_evidence(self, workspace_id: str, investigation_id: str) -> list[EvidenceItem]:
        workspace = self._member(workspace_id)
        row = self._get(workspace.id, investigation_id)
        return [self._evidence_schema(item, workspace.slug) for item in self._evidence_rows(row.id)]

    def add_hypothesis(self, workspace_id: str, investigation_id: str, payload: HypothesisWriteRequest, *, demonstration: bool = False) -> Hypothesis:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        supporting = self._evidence_ids(row.id, payload.supporting_evidence_ids)
        contradicting = self._evidence_ids(row.id, payload.contradicting_evidence_ids)
        record = HypothesisRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            investigation_id=row.id,
            statement=payload.statement.strip(),
            status=payload.status,
            supporting_evidence_ids=supporting,
            contradicting_evidence_ids=contradicting,
            assessment_notes=payload.assessment_notes,
            demonstration=demonstration,
        )
        self.session.add(record)
        row.updated_at = utcnow()
        self._activity(row, "hypothesis_added", "Hypothesis recorded.", "hypothesis", record.id)
        self.session.flush()
        return self._hypothesis_schema(record)

    def patch_hypothesis(
        self, workspace_id: str, investigation_id: str, hypothesis_id: str, payload: HypothesisPatchRequest
    ) -> Hypothesis:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        record = self.session.get(HypothesisRecord, hypothesis_id)
        if record is None or record.investigation_id != row.id:
            raise HypothesisNotFound("Hypothesis is not part of this investigation.")
        data = payload.model_dump(exclude_unset=True)
        previous = record.status
        if "supporting_evidence_ids" in data:
            data["supporting_evidence_ids"] = self._evidence_ids(row.id, data["supporting_evidence_ids"] or [])
        if "contradicting_evidence_ids" in data:
            data["contradicting_evidence_ids"] = self._evidence_ids(row.id, data["contradicting_evidence_ids"] or [])
        for key, value in data.items():
            setattr(record, key, value)
        record.updated_at = utcnow()
        row.updated_at = record.updated_at
        if "status" in data and data["status"] != previous:
            self._activity(row, "hypothesis_assessment_changed", f"Hypothesis status changed to {record.status}.", "hypothesis", record.id)
        else:
            self._activity(row, "hypothesis_updated", "Hypothesis updated.", "hypothesis", record.id)
        return self._hypothesis_schema(record)

    def add_finding(self, workspace_id: str, investigation_id: str, payload: FindingWriteRequest, *, demonstration: bool = False) -> Finding:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        evidence_ids = self._evidence_ids(row.id, payload.evidence_ids)
        if payload.assessment == "observed_fact" and not evidence_ids:
            raise InvalidInvestigationRequest("Evidence-backed findings require at least one evidence reference.")
        record = FindingRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            investigation_id=row.id,
            statement=payload.statement.strip(),
            evidence_ids=evidence_ids,
            limitations=payload.limitations,
            assessment=payload.assessment,
            created_by=self.workspaces.identity.id,
            demonstration=demonstration,
        )
        self.session.add(record)
        row.updated_at = utcnow()
        self._activity(row, "finding_recorded", "Finding recorded.", "finding", record.id)
        self.session.flush()
        return self._finding_schema(record)

    def add_decision(self, workspace_id: str, investigation_id: str, payload: DecisionWriteRequest, *, demonstration: bool = False) -> Decision:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        evidence_ids = self._evidence_ids(row.id, payload.evidence_ids)
        supersedes = None
        if payload.supersedes_id:
            supersedes = self.session.get(DecisionRecord, payload.supersedes_id)
            if supersedes is None or supersedes.investigation_id != row.id:
                raise DecisionNotFound("Superseded decision is not part of this investigation.")
            if supersedes.status != "superseded":
                supersedes.status = "superseded"
        record = DecisionRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            investigation_id=row.id,
            statement=payload.statement.strip(),
            rationale=payload.rationale,
            alternatives=payload.alternatives,
            uncertainty=payload.uncertainty,
            evidence_ids=evidence_ids,
            status=payload.status if payload.status != "superseded" else "recorded",
            supersedes_id=supersedes.id if supersedes else None,
            recorded_by=self.workspaces.identity.id,
            demonstration=demonstration,
        )
        self.session.add(record)
        row.updated_at = utcnow()
        event = "decision_superseded" if supersedes else "decision_recorded"
        self._activity(row, event, "Decision recorded. This does not execute an action.", "decision", record.id)
        self.session.flush()
        return self._decision_schema(record)

    def add_follow_up(self, workspace_id: str, investigation_id: str, payload: FollowUpWriteRequest, *, demonstration: bool = False) -> FollowUp:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        if payload.decision_id:
            decision = self.session.get(DecisionRecord, payload.decision_id)
            if decision is None or decision.investigation_id != row.id:
                raise DecisionNotFound("Follow-up decision is not part of this investigation.")
        assigned = self._optional_member(workspace.id, payload.assigned_identity)
        record = FollowUpRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            investigation_id=row.id,
            description=payload.description.strip(),
            assigned_identity=assigned,
            due_date=payload.due_date,
            decision_id=payload.decision_id,
            demonstration=demonstration,
        )
        self.session.add(record)
        row.updated_at = utcnow()
        self._activity(row, "follow_up_added", "Follow-up recorded.", "follow_up", record.id)
        self.session.flush()
        return self._follow_up_schema(record)

    def patch_follow_up(
        self, workspace_id: str, investigation_id: str, follow_up_id: str, payload: FollowUpPatchRequest
    ) -> FollowUp:
        workspace = self._editor(workspace_id)
        row = self._get(workspace.id, investigation_id)
        record = self.session.get(FollowUpRecord, follow_up_id)
        if record is None or record.investigation_id != row.id:
            raise FollowUpNotFound("Follow-up is not part of this investigation.")
        if payload.description:
            record.description = payload.description
        if payload.status == "complete" and record.status != "complete":
            record.status = "complete"
            record.completed_at = utcnow()
            self._activity(row, "follow_up_completed", "Follow-up marked complete. This does not prove an external action.", "follow_up", record.id)
        elif payload.status == "open" and record.status == "complete":
            record.status = "open"
            record.completed_at = None
            self._activity(row, "follow_up_reopened", "Follow-up reopened.", "follow_up", record.id)
        row.updated_at = utcnow()
        return self._follow_up_schema(record)

    def activity(self, workspace_id: str, investigation_id: str) -> list[ActivityEvent]:
        workspace = self._member(workspace_id)
        row = self._get(workspace.id, investigation_id)
        return [self._activity_schema(item) for item in self._activity_rows(row.id)]

    def report(self, workspace_id: str, investigation_id: str, fmt: str = "json") -> tuple[str, bytes]:
        detail = self.get(workspace_id, investigation_id)
        if fmt == "markdown":
            text = report_markdown(detail)
            return "text/markdown", text.encode("utf-8")
        payload = report_json(detail)
        from app.investigations.reports import report_bytes

        return "application/json", report_bytes(payload)

    def context(self, workspace_id: str, investigation_id: str) -> AgentInvestigationContext:
        detail = self.get(workspace_id, investigation_id)
        revisions = sorted({item.ontology_revision_id for item in detail.evidence if item.ontology_revision_id})
        limit = 8
        evidence_path = f"/api/v1/workspaces/{detail.workspace_id}/investigations/{detail.id}/evidence"
        evidence = detail.evidence[:limit]
        values = captured_values(evidence)
        hypotheses = detail.hypotheses[:limit]
        findings = detail.findings[:limit]
        decisions = detail.decisions[:limit]
        follow_ups = detail.follow_ups[:limit]
        return AgentInvestigationContext(
            workspace_id=detail.workspace_id,
            investigation_id=detail.id,
            investigation_reference=detail.reference,
            business_question=detail.business_question,
            status=detail.status,
            priority=detail.priority,
            ontology_revision_references=revisions,
            evidence_references=[
                {
                    "id": item.id,
                    "kind": item.kind,
                    "title": item.title,
                    "provenance": item.provenance,
                    "user_provided": item.user_provided,
                    "source_reference": item.source_reference,
                    "ontology_revision_id": item.ontology_revision_id,
                    "dataset_version_id": item.dataset_version_id,
                    "content_hash": item.content_hash,
                    "captured_at": item.captured_at.isoformat(),
                    "captured": values[item.id],
                }
                for item in evidence
            ],
            hypotheses=[
                {
                    "id": item.id,
                    "status": item.status,
                    "demonstration": item.demonstration,
                    "untrusted_statement": True,
                }
                for item in hypotheses
            ],
            findings=[
                {
                    "id": item.id,
                    "assessment": item.assessment,
                    "demonstration": item.demonstration,
                    "untrusted_statement": True,
                }
                for item in findings
            ],
            limitations=[item for item in [detail.limitations] if item]
            + [lim for evidence_item in detail.evidence for lim in evidence_item.limitations][:12],
            decisions=[
                {
                    "id": item.id,
                    "status": item.status,
                    "demonstration": item.demonstration,
                    "executes_action": False,
                }
                for item in decisions
            ],
            follow_up_references=[
                {"id": item.id, "status": item.status, "demonstration": item.demonstration} for item in follow_ups
            ],
            evidence_included_count=len(evidence),
            evidence_total_count=len(detail.evidence),
            evidence_truncated=len(detail.evidence) > limit,
            hypothesis_included_count=len(hypotheses),
            hypothesis_total_count=len(detail.hypotheses),
            hypothesis_truncated=len(detail.hypotheses) > limit,
            finding_included_count=len(findings),
            finding_total_count=len(detail.findings),
            finding_truncated=len(detail.findings) > limit,
            decision_included_count=len(decisions),
            decision_total_count=len(detail.decisions),
            decision_truncated=len(detail.decisions) > limit,
            follow_up_included_count=len(follow_ups),
            follow_up_total_count=len(detail.follow_ups),
            follow_up_truncated=len(detail.follow_ups) > limit,
            additional_evidence_path=evidence_path,
            available_capabilities=[
                "get_investigation_context",
                "list_investigation_evidence",
            ],
            agent_status=self.settings.agent_status,
        )

    def recent_activity(self, workspace_id: str, limit: int = 8) -> list[ActivityEvent]:
        workspace = self._member(workspace_id)
        rows = list(
            self.session.scalars(
                select(InvestigationActivityRecord)
                .where(InvestigationActivityRecord.workspace_id == workspace.id)
                .order_by(InvestigationActivityRecord.created_at.desc())
                .limit(limit)
            )
        )
        return [self._activity_schema(item) for item in rows]

    def get_by_seed(self, workspace_id: str, seed_key: str) -> Optional[InvestigationRecord]:
        return self.session.scalar(
            select(InvestigationRecord).where(
                InvestigationRecord.workspace_id == workspace_id,
                InvestigationRecord.seed_key == seed_key,
            )
        )

    def _assert_resolvable(self, row: InvestigationRecord) -> None:
        if not (row.outcome_statement or "").strip():
            raise InvalidLifecycleTransition("Resolving an investigation requires a documented outcome.")
        if not (row.limitations or "").strip():
            raise InvalidLifecycleTransition("Resolving an investigation requires documented limitations.")
        decisions = list(
            self.session.scalars(
                select(DecisionRecord).where(
                    DecisionRecord.investigation_id == row.id,
                    DecisionRecord.status.in_(("proposed", "recorded")),
                )
            )
        )
        if not decisions and not (row.no_decision_reason or "").strip():
            raise InvalidLifecycleTransition(
                "Resolving an investigation requires a decision or a documented reason why no decision was taken."
            )

    def _get(self, workspace_id: str, investigation_id: str) -> InvestigationRecord:
        row = self.session.get(InvestigationRecord, investigation_id)
        if row is None or row.workspace_id != workspace_id:
            raise InvestigationNotFound("Investigation is not available in this workspace.")
        return row

    def _count(self, workspace_id: str) -> int:
        return int(
            self.session.scalar(
                select(func.count()).select_from(InvestigationRecord).where(InvestigationRecord.workspace_id == workspace_id)
            )
            or 0
        )

    def _next_reference(self, workspace_id: str) -> str:
        count = self._count(workspace_id)
        return f"INV-{count + 1:04d}"

    def _optional_member(self, workspace_id: str, identity_id: str | None) -> str | None:
        if not identity_id:
            return None
        membership = self.session.scalar(
            select(MembershipRecord).where(
                MembershipRecord.workspace_id == workspace_id,
                MembershipRecord.identity_id == identity_id,
            )
        )
        if membership is None:
            raise InvalidInvestigationRequest("Owner must be a member of this workspace.")
        return identity_id

    def _evidence_ids(self, investigation_id: str, ids: list[str]) -> list[str]:
        if not ids:
            return []
        rows = list(
            self.session.scalars(
                select(EvidenceItemRecord).where(
                    EvidenceItemRecord.investigation_id == investigation_id,
                    EvidenceItemRecord.id.in_(ids),
                )
            )
        )
        found = {item.id for item in rows}
        missing = [item for item in ids if item not in found]
        if missing:
            raise EvidenceNotFound("Evidence IDs must belong to this investigation.")
        return ids

    def _evidence_rows(self, investigation_id: str) -> list[EvidenceItemRecord]:
        return list(
            self.session.scalars(
                select(EvidenceItemRecord)
                .where(EvidenceItemRecord.investigation_id == investigation_id)
                .order_by(EvidenceItemRecord.captured_at.asc())
            )
        )

    def _activity_rows(self, investigation_id: str) -> list[InvestigationActivityRecord]:
        return list(
            self.session.scalars(
                select(InvestigationActivityRecord)
                .where(InvestigationActivityRecord.investigation_id == investigation_id)
                .order_by(InvestigationActivityRecord.created_at.asc())
            )
        )

    def _activity(
        self,
        investigation: InvestigationRecord,
        event_type: str,
        summary: str,
        resource_kind: str | None = None,
        resource_id: str | None = None,
    ) -> None:
        self.session.add(
            InvestigationActivityRecord(
                id=str(uuid4()),
                workspace_id=investigation.workspace_id,
                investigation_id=investigation.id,
                event_type=event_type,
                actor=self.workspaces.identity.id,
                resource_kind=resource_kind,
                resource_id=resource_id,
                summary=summary[:400],
            )
        )

    def _summary(self, row: InvestigationRecord) -> InvestigationSummary:
        evidence_count = int(
            self.session.scalar(
                select(func.count())
                .select_from(EvidenceItemRecord)
                .where(EvidenceItemRecord.investigation_id == row.id)
            )
            or 0
        )
        return InvestigationSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            reference=row.reference,
            title=row.title,
            category=row.category,  # type: ignore[arg-type]
            priority=row.priority,  # type: ignore[arg-type]
            status=row.status,  # type: ignore[arg-type]
            owner_identity=row.owner_identity,
            created_by=row.created_by,
            demonstration=row.demonstration,
            evidence_count=evidence_count,
            created_at=row.created_at,
            updated_at=row.updated_at,
            closed_at=row.closed_at,
        )

    def _detail(self, row: InvestigationRecord) -> InvestigationDetail:
        workspace = self.workspaces.get(row.workspace_id)
        return InvestigationDetail(
            **self._summary(row).model_dump(),
            description=row.description,
            business_question=row.business_question,
            outcome_statement=row.outcome_statement,
            limitations=row.limitations,
            no_decision_reason=row.no_decision_reason,
            evidence=[self._evidence_schema(item, workspace.slug) for item in self._evidence_rows(row.id)],
            hypotheses=[self._hypothesis_schema(item) for item in self.session.scalars(
                select(HypothesisRecord).where(HypothesisRecord.investigation_id == row.id).order_by(HypothesisRecord.created_at.asc())
            )],
            findings=[self._finding_schema(item) for item in self.session.scalars(
                select(FindingRecord).where(FindingRecord.investigation_id == row.id).order_by(FindingRecord.created_at.asc())
            )],
            decisions=[self._decision_schema(item) for item in self.session.scalars(
                select(DecisionRecord).where(DecisionRecord.investigation_id == row.id).order_by(DecisionRecord.recorded_at.asc())
            )],
            follow_ups=[self._follow_up_schema(item) for item in self.session.scalars(
                select(FollowUpRecord).where(FollowUpRecord.investigation_id == row.id).order_by(FollowUpRecord.created_at.asc())
            )],
            activity=[self._activity_schema(item) for item in self._activity_rows(row.id)],
        )

    def _evidence_schema(self, row: EvidenceItemRecord, slug: str) -> EvidenceItem:
        href = None
        snapshot = row.snapshot_json or {}
        if row.kind.startswith("analytical"):
            href = f"/w/{slug}/intelligence"
        elif row.kind.startswith("entity") or row.kind in {"related_records", "contextual_metric"}:
            entity_slug = snapshot.get("entity_slug")
            href = f"/w/{slug}/customers/{entity_slug}" if entity_slug else f"/w/{slug}/customers"
        elif row.kind in {"dataset", "dataset_version", "schema_observation", "profile_summary", "contract_result"}:
            dataset_id = snapshot.get("dataset_id")
            href = f"/w/{slug}/data/hub/{dataset_id}" if dataset_id else f"/w/{slug}/data/hub"
        elif row.kind in {"pipeline_run"}:
            href = f"/w/{slug}/data/pipelines"
        elif row.kind in {"operational_observation", "quality_result", "freshness", "operational_alert", "lineage_dependency"}:
            href = f"/w/{slug}/data/quality"
            if snapshot.get("category") == PIPELINE_RUN:
                href = f"/w/{slug}/data/pipelines"
        return EvidenceItem(
            id=row.id,
            investigation_id=row.investigation_id,
            kind=row.kind,  # type: ignore[arg-type]
            title=row.title,
            source_reference=row.source_reference,
            provenance=row.provenance,  # type: ignore[arg-type]
            captured_at=row.captured_at,
            observed_at=row.observed_at,
            evaluated_at=row.evaluated_at,
            ontology_revision_id=row.ontology_revision_id,
            dataset_version_id=row.dataset_version_id,
            snapshot=row.snapshot_json or {},
            limitations=list(row.limitations_json or []),
            content_hash=row.content_hash,
            user_provided=row.user_provided,
            source_available=row.source_available,
            created_by=row.created_by,
            href=href,
        )

    def _hypothesis_schema(self, row: HypothesisRecord) -> Hypothesis:
        return Hypothesis(
            id=row.id,
            investigation_id=row.investigation_id,
            statement=row.statement,
            status=row.status,  # type: ignore[arg-type]
            supporting_evidence_ids=list(row.supporting_evidence_ids or []),
            contradicting_evidence_ids=list(row.contradicting_evidence_ids or []),
            assessment_notes=row.assessment_notes,
            demonstration=row.demonstration,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _finding_schema(self, row: FindingRecord) -> Finding:
        return Finding(
            id=row.id,
            investigation_id=row.investigation_id,
            statement=row.statement,
            evidence_ids=list(row.evidence_ids or []),
            limitations=row.limitations,
            assessment=row.assessment,  # type: ignore[arg-type]
            created_by=row.created_by,
            demonstration=row.demonstration,
            created_at=row.created_at,
        )

    def _decision_schema(self, row: DecisionRecord) -> Decision:
        return Decision(
            id=row.id,
            investigation_id=row.investigation_id,
            statement=row.statement,
            rationale=row.rationale,
            alternatives=row.alternatives,
            uncertainty=row.uncertainty,
            evidence_ids=list(row.evidence_ids or []),
            status=row.status,  # type: ignore[arg-type]
            supersedes_id=row.supersedes_id,
            recorded_by=row.recorded_by,
            demonstration=row.demonstration,
            recorded_at=row.recorded_at,
        )

    def _follow_up_schema(self, row: FollowUpRecord) -> FollowUp:
        return FollowUp(
            id=row.id,
            investigation_id=row.investigation_id,
            description=row.description,
            assigned_identity=row.assigned_identity,
            status=row.status,  # type: ignore[arg-type]
            due_date=row.due_date,
            decision_id=row.decision_id,
            demonstration=row.demonstration,
            created_at=row.created_at,
            completed_at=row.completed_at,
        )

    def _activity_schema(self, row: InvestigationActivityRecord) -> ActivityEvent:
        return ActivityEvent(
            id=row.id,
            investigation_id=row.investigation_id,
            event_type=row.event_type,
            actor=row.actor,
            resource_kind=row.resource_kind,
            resource_id=row.resource_id,
            summary=row.summary,
            created_at=row.created_at,
        )

    def _member(self, workspace_id: str):
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str):
        workspace = self.workspaces.get(workspace_id)
        if ROLE_RANK.get(workspace.role or "viewer", 0) < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Viewers cannot mutate investigations.")
        if workspace.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        return workspace
