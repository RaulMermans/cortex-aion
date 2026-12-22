"""Role-oriented dashboards built from what the workspace has published. They arrange widgets and grant nothing."""
from __future__ import annotations

import re

from app.customization.schemas import PresetSummary
from app.intelligence.schemas import PublishedMetric
from app.workspaces.schemas import DashboardConfiguration, DashboardWidget
from app.workspaces.templates import default_dashboard_for

PRESETS = {
    "executive": ("Executive", "Performance, changes and decisions."),
    "finance": ("Finance", "Money metrics and where they come from."),
    "operations": ("Operations", "Data quality, pipelines and connections."),
    "analyst": ("Analyst", "Distributions, breakdowns and saved views."),
}
AGGREGATION_ORDER = ("sum", "count", "average", "count_distinct", "max", "min")
CURRENCY = re.compile(r"[A-Z]{3}")


def is_money(metric: PublishedMetric) -> bool:
    return bool(metric.currency_property_id or CURRENCY.fullmatch(metric.unit or ""))


def category(metric: PublishedMetric):
    return next((item for item in metric.compatible_dimensions if item.semantic_type == "category"), None)


def ranked(metrics: list[PublishedMetric]) -> list[PublishedMetric]:
    """Calculable and dated metrics first, then the entity with most data, then totals of money before other measures."""
    return sorted(
        metrics,
        key=lambda item: (
            not item.executable,
            not item.compatible_date_properties,
            -(item.source_rows or 0),
            item.entity_type_id,
            not is_money(item),
            AGGREGATION_ORDER.index(item.aggregation),
            item.name,
        ),
    )


def summaries(metrics: list[PublishedMetric]) -> list[PresetSummary]:
    ready = [item for item in metrics if item.executable]
    reasons = {
        "finance": None if any(is_money(item) for item in ready) else "No money metric can be calculated yet.",
        "analyst": None if ready else "No metric can be calculated yet.",
    }
    return [
        PresetSummary(id=key, name=name, description=text, available=reasons.get(key) is None, reason=reasons.get(key))  # type: ignore[arg-type]
        for key, (name, text) in PRESETS.items()
    ]


def widgets_for(preset: str, metrics: list[PublishedMetric]) -> list[DashboardWidget]:
    """`metrics` must already be ranked."""
    ready = [item for item in metrics if item.executable]
    if preset == "finance":
        ready = [item for item in ready if is_money(item)]
    dated = next((item for item in ready if item.compatible_date_properties), None)
    grouped = next((item for item in ready if category(item)), None)

    def widget(kind: str, metric: PublishedMetric | None = None, suffix: str = "") -> DashboardWidget:
        return DashboardWidget(id=f"{preset}-{kind.replace('_', '-')}{suffix}", type=kind, metric_id=metric.id if metric else None)  # type: ignore[arg-type]

    # Indicators read best side by side when they describe the same records and dates.
    same = [item for item in ready if item.entity_type_id == ready[0].entity_type_id]
    indicators = [widget("metric", item, f"-{index}") for index, item in enumerate(((same if len(same) > 2 else ready) or metrics)[:4])]
    trend = [widget("metric_trend", dated)] if dated else []
    breakdown = [widget("metric_breakdown", grouped)] if grouped else []
    distribution = [widget("metric_distribution", dated)] if dated else []
    if preset == "operations":
        return [widget(kind) for kind in ("quality_summary", "pipeline_summary", "connection_summary", "recent_investigations", "pending_approvals")]
    if preset == "analyst":
        return [*trend, *distribution, *breakdown, *indicators, widget("saved_views"), widget("quality_summary")]
    if preset == "finance":
        return [*indicators, *trend, *breakdown]
    return [*indicators, *trend, *breakdown, widget("recent_investigations"), widget("pending_approvals")]


def is_untouched(dashboard: DashboardConfiguration, industry: str) -> bool:
    """True while nobody has arranged the workspace dashboard, so the executive arrangement replaces nobody's choice."""

    def shape(item: DashboardConfiguration) -> list[tuple]:
        return [(widget.type, widget.metric_id, widget.title) for widget in item.widgets]

    return shape(dashboard) in (shape(default_dashboard_for(industry)), shape(default_dashboard_for("general")))
