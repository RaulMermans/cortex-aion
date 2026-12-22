"""Executive reports assembled from existing results. Nothing is stored and no model is called."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator

from app.customization.schemas import AttentionItem
from app.db.models import ConversationMessageRecord, ConversationRecord, utcnow
from app.intelligence.analysis import AnalysisService
from app.intelligence.schemas import AnalysisRequest, AnalysisResponse, ChartType
from app.workspaces.errors import WorkspaceError

MAX_TABLE_ROWS = 31
AION_NOTICE = "Written by Aion, an AI agent. Its wording is not a calculated result."


class _Item(BaseModel):
    heading: Optional[str] = Field(default=None, max_length=160)

    @field_validator("heading")
    @classmethod
    def _one_line(cls, value: Optional[str]) -> Optional[str]:
        return " ".join(value.split()) or None if value else None


class AnalysisItem(_Item):
    kind: Literal["analysis"]
    query: AnalysisRequest
    chart_type: ChartType = "line"
    note: Optional[str] = Field(default=None, max_length=2000)


class InvestigationItem(_Item):
    kind: Literal["investigation"]
    investigation_id: str = Field(max_length=36)


class OperationsItem(_Item):
    kind: Literal["operations"]


class NoteItem(_Item):
    kind: Literal["note"]
    text: str = Field(min_length=1, max_length=4000)


class AionItem(_Item):
    """Refers to a stored answer, so text typed in the browser can never appear as Aion's."""

    kind: Literal["aion"]
    message_id: str = Field(max_length=36)


ReportItem = Annotated[Union[AnalysisItem, InvestigationItem, OperationsItem, NoteItem, AionItem], Field(discriminator="kind")]


class ReportRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    objective: Optional[str] = Field(default=None, max_length=1000)
    period: Optional[str] = Field(default=None, max_length=80)
    items: list[ReportItem] = Field(min_length=1, max_length=16)
    format: Literal["json", "markdown"] = "json"

    @field_validator("title", "period")
    @classmethod
    def _one_line(cls, value: Optional[str]) -> Optional[str]:
        return " ".join(value.split()) if value else value


class ReportSection(BaseModel):
    kind: Literal["analysis", "investigation", "operations", "note", "aion"]
    author: Literal["calculated", "recorded", "person", "aion"]
    heading: str
    available: bool = True
    message: Optional[str] = None
    text: Optional[str] = None
    chart_type: Optional[str] = None
    analysis: Optional[AnalysisResponse] = None
    investigation: Optional[dict[str, Any]] = None
    attention: list[AttentionItem] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ReportDocument(BaseModel):
    format: Literal["cortex-aion-executive-report"] = "cortex-aion-executive-report"
    workspace_id: str
    workspace_name: str
    title: str
    objective: Optional[str] = None
    period: Optional[str] = None
    generated_at: datetime
    data_kinds: list[str] = Field(default_factory=list)
    sections: list[ReportSection]


class ReportBuilder:
    """`services` is the CustomizationService that already holds every module service for this request."""

    def __init__(self, services: Any) -> None:
        self.services = services

    def build(self, workspace_id: str, request: ReportRequest) -> ReportDocument:
        workspace = self.services.workspaces.get(workspace_id)
        self.services.intelligence.reuse_recent = True
        sections = []
        for item in request.items:
            try:
                sections.append(getattr(self, f"_{item.kind}")(workspace.id, item))
            except WorkspaceError as exc:
                # One removed source should not cost the reader the other sections.
                sections.append(
                    ReportSection(kind=item.kind, author="recorded", heading=item.heading or "Unavailable item", available=False, message=exc.message)
                )
        return ReportDocument(
            workspace_id=workspace.id,
            workspace_name=workspace.name,
            title=request.title,
            objective=request.objective,
            period=request.period,
            generated_at=utcnow(),
            data_kinds=sorted({item.analysis.result.execution_mode for item in sections if item.analysis}),
            sections=sections,
        )

    def _analysis(self, workspace_id: str, item: AnalysisItem) -> ReportSection:
        found = AnalysisService(self.services.intelligence).analyze(workspace_id, item.query)
        result = found.result
        ok = result.status == "ok"
        return ReportSection(
            kind="analysis",
            author="calculated",
            heading=item.heading or result.metric_name or "Metric",
            available=ok,
            message=None if ok else result.message or result.status.replace("_", " "),
            text=item.note,
            chart_type=item.chart_type,
            analysis=found,
            evidence=[text for text in (result.evidence_reference, _source(found)) if text],
            limitations=list(dict.fromkeys([*result.warnings, *found.comparison.limitations, *([found.comparison.reason] if found.comparison.reason else [])])),
        )

    def _investigation(self, workspace_id: str, item: InvestigationItem) -> ReportSection:
        case = self.services.investigations.get(workspace_id, item.investigation_id)
        return ReportSection(
            kind="investigation",
            author="recorded",
            heading=item.heading or case.title,
            investigation={
                "id": case.id,
                "reference": case.reference,
                "status": case.status,
                "priority": case.priority,
                "business_question": case.business_question,
                "demonstration": case.demonstration,
                "findings": [{"statement": x.statement, "assessment": x.assessment, "limitations": x.limitations} for x in case.findings],
                "decisions": [{"statement": x.statement, "status": x.status, "rationale": x.rationale} for x in case.decisions],
                "follow_ups": [{"description": x.description, "status": x.status} for x in case.follow_ups],
            },
            evidence=[f"{x.title} ({'provided by a person' if x.user_provided else x.provenance}, captured {x.captured_at:%Y-%m-%d})" for x in case.evidence],
            limitations=[case.limitations] if case.limitations else [],
        )

    def _operations(self, workspace_id: str, item: OperationsItem) -> ReportSection:
        items = self.services.attention(workspace_id)
        return ReportSection(
            kind="operations",
            author="calculated",
            heading=item.heading or "Operations and data",
            attention=items,
            message=None if items else "No open item was recorded when this report was made.",
        )

    def _note(self, _workspace_id: str, item: NoteItem) -> ReportSection:
        return ReportSection(kind="note", author="person", heading=item.heading or "Note", text=item.text)

    def _aion(self, workspace_id: str, item: AionItem) -> ReportSection:
        message = self.services.session.get(ConversationMessageRecord, item.message_id)
        owner = self.services.session.get(ConversationRecord, message.conversation_id) if message else None
        if (
            message is None
            or owner is None
            or message.workspace_id != workspace_id
            or message.role != "assistant"
            or owner.owner_identity != self.services.workspaces.identity.id
        ):
            return ReportSection(
                kind="aion", author="aion", heading=item.heading or "Aion", available=False, message="This Aion answer is not available to you."
            )
        return ReportSection(
            kind="aion",
            author="aion",
            heading=item.heading or "Aion's reading",
            text=message.content,
            evidence=[f"{x.get('title') or x.get('kind')} ({x.get('provenance') or 'source not stated'})" for x in message.citations_json or []],
            limitations=[AION_NOTICE],
        )


def _source(found: AnalysisResponse) -> str:
    source = found.result.provenance
    parts = [source.source_resource or ("workspace dataset" if source.dataset_id else source.provider)]
    if source.source_version:
        parts.append(f"version {source.source_version}")
    if source.data_from and source.data_through:
        parts.append(f"data from {source.data_from} to {source.data_through}")
    return f"{found.result.execution_mode.replace('_', ' ')} data: " + ", ".join(parts)


def _cell(value: Any) -> str:
    return str(value if value is not None else "no records").replace("|", "\\|").replace("\n", " ")


def _amount(value: Optional[str], unit: Optional[str]) -> str:
    return f"{value} {unit or ''}".strip() if value is not None else "no records"


def to_markdown(report: ReportDocument) -> str:
    lines = [f"# {report.title}", "", f"{report.workspace_name}. Generated {report.generated_at:%Y-%m-%d %H:%M} UTC."]
    if report.period:
        lines.append(f"Period: {report.period}.")
    if "synthetic" in report.data_kinds:
        lines += ["", "**Contains synthetic demonstration data. These are not real business results.**"]
    if report.objective:
        lines += ["", "## Objective", "", report.objective]
    for section in report.sections:
        lines += ["", f"## {section.heading}", ""]
        if section.author == "aion" and section.available:
            lines += [f"_{AION_NOTICE}_", ""]
        if not section.available:
            lines.append(f"Not available: {section.message}")
        if section.analysis and section.available:
            lines += _analysis_lines(section.analysis)
        if section.investigation:
            lines += _investigation_lines(section.investigation)
        lines += [f"- {item.title}. {item.detail}" for item in section.attention]
        if section.available and section.message:
            lines.append(section.message)
        if section.text:
            lines += ["", section.text]
        if section.evidence:
            lines += ["", "Evidence:", *[f"- {item}" for item in section.evidence]]
        notes = [item for item in section.limitations if item != AION_NOTICE]
        if notes:
            lines += ["", "Limits:", *[f"- {item}" for item in notes]]
    return "\n".join([*lines, ""])


def _analysis_lines(found: AnalysisResponse) -> list[str]:
    result, comparison = found.result, found.comparison
    unit = result.currency or result.unit
    lines = [f"**{_amount(result.value, unit)}**"]
    if found.period.date_from and found.period.date_to:
        lines[0] += f", {found.period.date_from} to {found.period.date_to}"
    if comparison.status == "ok":
        # A relative change of a percentage reads as points, so only the points are given.
        percent = f" ({comparison.change_pct:+.1%})" if comparison.change_pct is not None and unit != "%" else ""
        lines += ["", f"Earlier period {comparison.date_from} to {comparison.date_to}: {_amount(comparison.previous_value, unit)}. Change: {_amount(comparison.change, "points" if unit == "%" else unit)}{percent}."]
    if result.series:
        split = any(item.split for item in result.series)
        lines += ["", "| Group |" + (" Split |" if split else "") + " Value |", "| --- |" + (" --- |" if split else "") + " --- |"]
        for item in result.series[:MAX_TABLE_ROWS]:
            lines.append(f"| {_cell(item.label)} |" + (f" {_cell(item.split)} |" if split else "") + f" {_cell(item.value)} |")
        if len(result.series) > MAX_TABLE_ROWS:
            lines += ["", f"The first {MAX_TABLE_ROWS} of {len(result.series)} values are listed. The JSON export has all of them."]
    if found.insights:
        lines += ["", "Calculated findings:", *[f"- {item.title}. {item.basis}" for item in found.insights]]
    return lines


def _investigation_lines(case: dict[str, Any]) -> list[str]:
    lines = [f"{case['reference']}, {case['status'].replace('_', ' ')}, {case['priority']} priority."]
    if case["demonstration"]:
        lines.append("Demonstration record, not a real business decision.")
    if case["business_question"]:
        lines += ["", case["business_question"]]
    for key, name, text in (("findings", "Findings", "statement"), ("decisions", "Decisions", "statement"), ("follow_ups", "Next steps", "description")):
        lines += ["", f"{name}:", *([f"- {item[text]}" for item in case[key]] or ["- None recorded."])]
    return lines
