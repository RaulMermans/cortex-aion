"""Deterministic investigation reports from structured records. No LLM summaries."""
from __future__ import annotations

from datetime import datetime, timezone
from json import dumps
from typing import Any

from app.investigations.schemas import InvestigationDetail


def report_json(detail: InvestigationDetail, generated_at: datetime | None = None) -> dict[str, Any]:
    stamp = generated_at or datetime.now(timezone.utc)
    return {
        "format": "cortex-aion-investigation-report",
        "generated_at": stamp.isoformat(),
        "investigation": {
            "id": detail.id,
            "workspace_id": detail.workspace_id,
            "reference": detail.reference,
            "title": detail.title,
            "business_question": detail.business_question,
            "status": detail.status,
            "priority": detail.priority,
            "category": detail.category,
            "owner_identity": detail.owner_identity,
            "demonstration": detail.demonstration,
            "outcome_statement": detail.outcome_statement,
            "limitations": detail.limitations,
            "no_decision_reason": detail.no_decision_reason,
        },
        "evidence": [item.model_dump(mode="json") for item in detail.evidence],
        "hypotheses": [item.model_dump(mode="json") for item in detail.hypotheses],
        "findings": [item.model_dump(mode="json") for item in detail.findings],
        "decisions": [item.model_dump(mode="json") for item in detail.decisions],
        "follow_ups": [item.model_dump(mode="json") for item in detail.follow_ups],
        "source_references": sorted({item.source_reference for item in detail.evidence if item.source_reference}),
        "notes": [
            "Report is generated from stored records. It is not an LLM summary.",
            "A recorded decision does not execute an external action.",
            "Hypotheses are unverified explanations unless explicitly documented otherwise.",
        ],
    }


def report_markdown(detail: InvestigationDetail, generated_at: datetime | None = None) -> str:
    stamp = generated_at or datetime.now(timezone.utc)
    lines = [
        f"# {detail.reference}: {detail.title}",
        "",
        f"Generated: {stamp.isoformat()}",
        f"Status: {detail.status} · Priority: {detail.priority} · Category: {detail.category}",
        f"Owner: {detail.owner_identity or 'unassigned'} · Created by: {detail.created_by}",
    ]
    if detail.demonstration:
        lines.append("Demonstration content: yes. Seeded records are not real business decisions.")
    lines += ["", "## Business question", detail.business_question or detail.description or "Not recorded.", ""]
    lines += ["## Status and scope", detail.outcome_statement or "No documented outcome yet.", ""]
    lines += ["## Limitations", detail.limitations or "No investigation-level limitations recorded.", ""]
    lines.append("## Evidence inventory")
    if not detail.evidence:
        lines.append("No evidence attached.")
    for item in detail.evidence:
        label = "user-provided" if item.user_provided else item.provenance
        lines.append(
            f"- `{item.kind}` {item.title} · {label} · captured {item.captured_at.isoformat()}"
            + (f" · source {item.source_reference}" if item.source_reference else "")
        )
        if item.limitations:
            lines.append(f"  Limitations: {'; '.join(item.limitations)}")
    lines += ["", "## Hypotheses"]
    if not detail.hypotheses:
        lines.append("None recorded.")
    for item in detail.hypotheses:
        demo = " (demonstration)" if item.demonstration else ""
        lines.append(f"- [{item.status}] {item.statement}{demo}")
        lines.append(
            f"  Supporting: {len(item.supporting_evidence_ids)}; contradicting: {len(item.contradicting_evidence_ids)}"
        )
    lines += ["", "## Findings"]
    if not detail.findings:
        lines.append("None recorded.")
    for item in detail.findings:
        demo = " (demonstration)" if item.demonstration else ""
        lines.append(f"- [{item.assessment}] {item.statement}{demo}")
        if item.limitations:
            lines.append(f"  Limitations: {item.limitations}")
        lines.append(f"  Evidence refs: {len(item.evidence_ids)} · Author: {item.created_by}")
    lines += ["", "## Decisions"]
    if not detail.decisions:
        lines.append(detail.no_decision_reason or "No decision recorded.")
    for item in detail.decisions:
        demo = " (demonstration)" if item.demonstration else ""
        lines.append(f"- [{item.status}] {item.statement}{demo}")
        if item.rationale:
            lines.append(f"  Rationale: {item.rationale}")
        if item.uncertainty:
            lines.append(f"  Uncertainty: {item.uncertainty}")
        lines.append("  This is an application record. It does not authorize an external action.")
    lines += ["", "## Follow-ups"]
    if not detail.follow_ups:
        lines.append("None recorded.")
    for item in detail.follow_ups:
        demo = " (demonstration)" if item.demonstration else ""
        lines.append(f"- [{item.status}] {item.description}{demo}")
    lines += ["", "## Source references"]
    refs = sorted({item.source_reference for item in detail.evidence if item.source_reference})
    if not refs:
        lines.append("None.")
    for ref in refs:
        lines.append(f"- {ref}")
    lines += ["", "_Deterministic report from structured investigation records._", ""]
    return "\n".join(lines)


def report_bytes(payload: dict[str, Any]) -> bytes:
    return dumps(payload, indent=2, default=str).encode("utf-8")
