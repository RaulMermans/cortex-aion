"""Builds the command center: one period for every metric, plus what needs attention and what is worth reviewing."""
from __future__ import annotations

from datetime import date, timedelta
import logging
from typing import Any

from app.customization.presets import category, is_untouched, ranked, summaries, widgets_for
from app.customization.schemas import AttentionItem, DashboardResponse, WidgetResult
from app.intelligence.analysis import PERIOD_DAYS, AnalysisService
from app.intelligence.schemas import AnalysisRequest, AnalysisResponse, Insight, Period, PublishedMetric
from app.observability import log_event
from app.workspaces.schemas import DashboardWidget

logger = logging.getLogger("cortex.dashboard")
TITLES = {
    "metric": "Published metric",
    "metric_breakdown": "Metric breakdown",
    "metric_trend": "Trend",
    "metric_distribution": "Distribution",
    "quality_summary": "Data quality",
    "connection_summary": "Connections",
    "pipeline_summary": "Pipelines",
    "recent_investigations": "Investigations",
    "pending_approvals": "Pending approvals",
    "saved_views": "Saved views",
}
METRIC_WIDGETS = {"metric", "metric_breakdown", "metric_trend", "metric_distribution"}
LEVELS = {"error": 0, "warning": 1, "info": 2}
INSIGHT_ORDER = ("unusual_observation", "period_change", "largest_driver", "concentration", "reporting_gap")
MAX_INSIGHTS = 6
MAX_ATTENTION = 8
QUALITY_ALERTS = {"contract_failed", "missing_local_file", "stale_dataset", "mapping_review"}


class DashboardBuilder:
    """`services` is the CustomizationService that already holds every module service for this request."""

    def __init__(self, services: Any) -> None:
        self.services = services
        self.analysis = AnalysisService(services.intelligence)

    def build(
        self,
        workspace_id: str,
        *,
        period: str = "28d",
        compare: str = "previous_period",
        date_from: date | None = None,
        date_to: date | None = None,
        refresh: bool = False,
    ) -> DashboardResponse:
        detail = self.services.workspaces.get(workspace_id)
        self.services.intelligence.reuse_recent = not refresh
        context = self.services.ontology.context(workspace_id)
        published = self.services.intelligence.list_metrics(workspace_id, context.ontology_revision_id)
        self.metrics = ranked(published)
        chosen = detail.user_preferences.dashboard
        preset, widgets = chosen.preset, chosen.widgets
        if preset is None and not widgets:
            widgets = detail.configuration.dashboard.widgets
        if preset is None and is_untouched(chosen if widgets is chosen.widgets else detail.configuration.dashboard, detail.industry):
            preset = "executive"
        if preset:
            widgets = widgets_for(preset, self.metrics)
        self.compare = compare if date_from or period in PERIOD_DAYS else "none"  # nothing comes before all the data
        self.insights: list[Insight] = []
        shared, note = self._shared_period(workspace_id, widgets, period, date_from, date_to)
        self.period = shared
        results = [self._widget(detail.id, widget) for widget in widgets]
        return DashboardResponse(
            workspace_id=detail.id,
            widgets=results,
            preset=preset,
            presets=summaries(self.metrics),
            period=shared,
            period_note=note,
            attention=self.attention(detail.id),
            insights=self._ranked_insights(),
            ontology_status=context.status if context.status == "published" else "unpublished",
            published_revision=context.published_revision,
            configuration_source=detail.user_preferences.source,
        )

    def _chosen_metric(self, widget: DashboardWidget) -> PublishedMetric | None:
        if widget.metric_id:
            return next((item for item in self.metrics if item.id == widget.metric_id), None)
        return self.metrics[0] if self.metrics else None

    def _shared_period(self, workspace_id, widgets, preset: str, date_from: date | None, date_to: date | None) -> tuple[Period, str | None]:
        """Relative periods end on the last day of the first metric's data, so every widget covers the same days."""
        leading = next(
            (
                metric
                for metric in (self._chosen_metric(item) for item in widgets if item.type in METRIC_WIDGETS)
                if metric and metric.executable and metric.compatible_date_properties
            ),
            None,
        )
        if leading is None:
            return Period(), None
        if date_from or date_to:
            days = (date_to - date_from).days + 1 if date_from and date_to else None
            return Period(date_from=date_from, date_to=date_to, days=days), None
        first, last = self.services.intelligence.date_bounds(workspace_id, leading, leading.compatible_date_properties[0].id)
        if last is None:
            return Period(), "This source does not report its latest day. Choose dates to see a period; all available data is shown."
        if preset not in PERIOD_DAYS:
            return Period(date_from=first, date_to=last, days=(last - first).days + 1 if first else None, data_from=first, data_through=last), None
        start = last - timedelta(days=PERIOD_DAYS[preset] - 1)
        return Period(date_from=start, date_to=last, days=PERIOD_DAYS[preset], data_from=first, data_through=last), None

    def _widget(self, workspace_id: str, widget: DashboardWidget) -> WidgetResult:
        title = widget.title or TITLES[widget.type]
        try:
            if widget.type in METRIC_WIDGETS:
                return self._metric_widget(workspace_id, widget)
            status, message, provenance, payload = getattr(self, f"_{widget.type}")(workspace_id)
        except Exception as exc:
            log_event(logger, "dashboard_widget", level=logging.WARNING, outcome="failed", widget=widget.type, error=type(exc).__name__)
            status, message, provenance, payload = (
                "unavailable", "This widget could not be calculated from current workspace services.", None, {},
            )
        return WidgetResult(id=widget.id, type=widget.type, title=title, status=status, message=message, provenance=provenance, payload=payload)

    def _metric_widget(self, workspace_id: str, widget: DashboardWidget) -> WidgetResult:
        def refuse(status: str, message: str, title: str = "") -> WidgetResult:
            return WidgetResult(
                id=widget.id, type=widget.type, title=widget.title or title or TITLES[widget.type], status=status, message=message  # type: ignore[arg-type]
            )

        metric = self._chosen_metric(widget)
        if metric is None:
            if widget.metric_id and self.metrics:
                return refuse("stale", "The configured metric is not in the current published revision.")
            return refuse("unavailable", "Publish an ontology revision with metrics to calculate this.")
        dimension = category(metric)
        dates = metric.compatible_date_properties
        request: dict[str, Any] = {"metric_id": metric.id, "ontology_revision_id": metric.ontology_revision_id}
        if dates and self.period.date_from:
            request |= {"date_property_id": dates[0].id, "date_from": self.period.date_from, "date_to": self.period.date_to, "compare": self.compare}
        over_time = {"date_property_id": dates[0].id, "time_granularity": self._time_unit()} if dates else {}
        if widget.type == "metric":
            request |= over_time
        elif widget.type == "metric_breakdown":
            if dimension is None:
                return refuse("unavailable", "This metric has no published category to break it down by.", metric.name)
            request |= {"group_by_property_ids": [dimension.id], "limit": 12, "drivers_property_id": dimension.id}
        elif not dates:
            return refuse("unavailable", "This metric has no published date.", metric.name)
        else:
            request |= over_time
            if widget.type == "metric_trend" and dimension is not None:
                request["drivers_property_id"] = dimension.id
        found = self.analysis.analyze(workspace_id, AnalysisRequest(**request), statistics=widget.type in {"metric_trend", "metric_distribution"})
        self.insights += found.insights
        if widget.type == "metric_trend" and dimension is not None and found.result.status == "ok":
            # The total can hide a change in one group, so each group is also checked against its own history.
            groups = {**request, "compare": "none", "drivers_property_id": None, "split_by_property_id": dimension.id}
            each = self.analysis.analyze(workspace_id, AnalysisRequest(**groups))
            self.insights += [item for item in each.insights if item.type == "unusual_observation"]
        ok = found.result.status == "ok"
        message = None if ok else "Definition only" if found.result.status == "incomplete_definition" else (
            found.result.message or found.result.status.replace("_", " ")
        )
        return WidgetResult(
            id=widget.id,
            type=widget.type,
            title=widget.title or metric.name,
            status="ok" if ok else "unavailable",
            message=message,
            provenance=found.result.execution_mode,
            payload=self._payload(found, dimension.name if dimension else None),
        )

    def _payload(self, found: AnalysisResponse, dimension: str | None) -> dict[str, Any]:
        return {
            **found.result.model_dump(mode="json"),
            "query": found.query.model_dump(mode="json", exclude_none=True),
            "comparison": found.comparison.model_dump(mode="json"),
            "previous_series": [item.model_dump(mode="json") for item in found.previous.series] if found.previous else [],
            "drivers": found.drivers.model_dump(mode="json") if found.drivers else None,
            "statistics": found.statistics.model_dump(mode="json"),
            "dimension": dimension,
        }

    def _time_unit(self) -> str:
        days = self.period.days
        return "month" if days is None or days > 400 else "week" if days > 120 else "day"

    def _ranked_insights(self) -> list[Insight]:
        found: dict[tuple, Insight] = {}
        for item in self.insights:
            # Metrics from the same source share its gaps, so one finding is enough.
            key = ("gap", item.observed, item.source) if item.type == "reporting_gap" else (item.id,)
            found.setdefault(key, item)
        ordered = sorted(found.values(), key=lambda item: INSIGHT_ORDER.index(item.type))
        # At most three of a kind, so one noisy metric does not push the others out.
        kept = [item for index, item in enumerate(ordered) if sum(other.type == item.type for other in ordered[:index]) < 3]
        return kept[:MAX_INSIGHTS]

    def attention(self, workspace_id: str) -> list[AttentionItem]:
        items: list[AttentionItem] = []
        grouped: dict[tuple[str, str], list[Any]] = {}
        for alert in self.services.operations.alerts(workspace_id):
            if not alert.acknowledged and alert.severity in {"error", "warning"}:
                grouped.setdefault((alert.category, alert.provenance), []).append(alert)
        for (kind, provenance), alerts in grouped.items():
            first = alerts[0]
            quality = kind in QUALITY_ALERTS
            items.append(
                AttentionItem(
                    id=f"alert:{kind}:{provenance}",
                    kind="data_quality" if quality else "pipeline",
                    level=first.severity,
                    title=first.title if len(alerts) == 1 else f"{first.title} and {len(alerts) - 1} more",
                    detail=first.recommended_action,
                    route="data/quality" if quality else "data/pipelines",
                    provenance=provenance,
                    count=len(alerts),
                )
            )
        for item in self.services.integrations.list_connections(workspace_id):
            if item.enabled and item.status in {"degraded", "unavailable"}:
                items.append(
                    AttentionItem(
                        id=f"connection:{item.id}", kind="connection", level="warning", title=f"{item.name} is {item.status}",
                        detail="The last check did not succeed. Metrics from this source may be unavailable.", route="data/connections",
                    )
                )
        for case in self.services.investigations.list_investigations(workspace_id).investigations:
            if case.status not in {"resolved", "archived"} and case.priority in {"high", "critical"}:
                items.append(
                    AttentionItem(
                        id=f"investigation:{case.id}", kind="investigation", level="warning", title=case.title,
                        detail=f"{case.priority.capitalize()} priority, {case.status.replace('_', ' ')}.", route=f"investigations/{case.id}",
                        provenance="synthetic_demonstration" if case.demonstration else None,
                    )
                )
        waiting = self.services.governance.list_proposals(workspace_id, status="pending_approval")
        if waiting.total:
            items.append(
                AttentionItem(
                    id="approvals", kind="approval", level="warning", count=waiting.total,
                    title=f"{waiting.total} {'decision is' if waiting.total == 1 else 'decisions are'} waiting for approval",
                    detail="Nothing happens until a person approves or rejects.", route="approvals",
                )
            )
        metrics = self.services.intelligence.list_metrics(workspace_id)
        blocked = [item for item in metrics if not item.executable]
        if blocked and len(blocked) == len(metrics):
            items.append(
                AttentionItem(
                    id="metrics", kind="definition", level="info", count=len(blocked),
                    title=f"None of the {len(blocked)} published metrics can be calculated yet",
                    detail=blocked[0].availability_reason or "Their source is not available.", route="data/connections",
                )
            )
        return sorted(items, key=lambda item: LEVELS[item.level])[:MAX_ATTENTION]

    def _quality_summary(self, workspace_id: str) -> tuple:
        quality = self.services.operations.quality(workspace_id)
        if quality.datasets_total == 0:
            return "unavailable", "No datasets are registered, so quality cannot be summarized.", None, {}
        return "ok", None, "locally_observed", {
            "datasets_total": quality.datasets_total,
            "rules_failed": quality.rules_failed,
            "rules_passed": quality.rules_passed,
            "rules_not_evaluated": quality.rules_not_evaluated,
        }

    def _pipeline_summary(self, workspace_id: str) -> tuple:
        overview = self.services.operations.overview(workspace_id)
        if not overview.pipelines:
            return "empty", "No pipelines are registered.", None, {}
        runs = overview.latest_outcomes[:5]
        return "ok", None, runs[0].provenance.provenance if runs else None, {
            "pipelines": overview.pipelines,
            "runs": [
                {"name": item.pipeline_name, "status": item.status, "completed_at": item.completed_at, "provenance": item.provenance.provenance}
                for item in runs
            ],
        }

    def _connection_summary(self, workspace_id: str) -> tuple:
        connections = self.services.integrations.list_connections(workspace_id)
        if not connections:
            return "unavailable", "No workspace connections are registered.", None, {}
        counts: dict[str, int] = {}
        for item in connections:
            counts[item.status] = counts.get(item.status, 0) + 1
        return "ok", None, None, {"total": len(connections), "by_status": counts}

    def _recent_investigations(self, workspace_id: str) -> tuple:
        listing = self.services.investigations.list_investigations(workspace_id)
        if listing.total == 0:
            return "empty", "No investigations are recorded in this workspace.", None, {}
        return "ok", None, None, {"open_count": listing.open_count, "items": [item.model_dump(mode="json") for item in listing.investigations[:5]]}

    def _pending_approvals(self, workspace_id: str) -> tuple:
        listing = self.services.governance.list_proposals(workspace_id, status="pending_approval")
        payload = {"total": listing.total, "items": [item.model_dump(mode="json") for item in listing.proposals[:5]]}
        return ("ok", None, None, payload) if listing.total else ("empty", "No proposals are waiting for approval.", None, payload)

    def _saved_views(self, workspace_id: str) -> tuple:
        views = self.services.saved_views(workspace_id).views
        if not views:
            return "empty", "Save an analysis in Intelligence and it appears here.", None, {}
        return "ok", None, None, {"items": [item.model_dump(mode="json") for item in views[:6]]}
