"""Compose dashboard, onboarding, saved views and integration hub from existing services."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import Settings
from app.customization.schemas import (
    DashboardResponse,
    IntegrationHubItem,
    IntegrationHubResponse,
    OnboardingResponse,
    OnboardingStep,
    SavedBusinessView,
    SavedViewsResponse,
    WidgetResult,
)
from app.datasets.service import DatasetService
from app.entities.service import EntityService
from app.governance.service import GovernanceService
from app.integrations.service import IntegrationService
from app.intelligence.schemas import AnalyticalQuery
from app.intelligence.service import IntelligenceService
from app.investigations.service import InvestigationService
from app.ontology.service import OntologyService
from app.operations.service import OperationsService
from app.workspaces.schemas import DashboardWidget
from app.workspaces.service import WorkspaceService

PROVIDER_CATALOG = (
    {
        "provider_type": "foundry",
        "display_name": "Microsoft Foundry",
        "capabilities": ["verify"],
        "setup": [
            "Operator configures Foundry project references on the backend.",
            "Live agent turns remain opt-in and unverified until a real turn is observed.",
        ],
        "restrictions": ["No credentials in workspace settings.", "Agent tools stay read-only unless separately authorized."],
    },
    {
        "provider_type": "databricks_sql",
        "display_name": "Azure Databricks",
        "capabilities": ["verify", "semantic_query"],
        "setup": ["Operator binding required.", "CORTEX_LIVE_INTEGRATIONS must be enabled by the operator."],
        "restrictions": ["Read-only.", "No arbitrary SQL.", "Compute-sensitive operations stay gated."],
    },
    {
        "provider_type": "delta_gold",
        "display_name": "RetailSur Gold (Delta)",
        "capabilities": ["verify", "discover", "inspect", "semantic_query"],
        "setup": ["CORTEX_RETAILSUR_LIVE_ENABLED must be set by the operator."],
        "restrictions": ["One approved table.", "RetailSur owners only.", "Read-only aggregates."],
    },
    {
        "provider_type": "unity_catalog",
        "display_name": "Unity Catalog",
        "capabilities": ["verify", "discover", "inspect"],
        "setup": ["Operator binding required.", "Authorized catalog prefixes only."],
        "restrictions": ["Discovery cannot leave authorized resources."],
    },
    {
        "provider_type": "adls_gen2",
        "display_name": "Azure Data Lake Storage",
        "capabilities": ["verify", "discover", "inspect", "preview"],
        "setup": ["Operator binding required.", "Container allowlist is operator-owned."],
        "restrictions": ["No SAS tokens or user-supplied URLs."],
    },
    {
        "provider_type": "azure_data_factory",
        "display_name": "Azure Data Factory",
        "capabilities": ["verify", "operations_observe"],
        "setup": ["Operator binding required.", "Observation only; this app does not start pipelines."],
        "restrictions": ["Pipeline rerun remains blocked by governance policy."],
    },
    {
        "provider_type": "local",
        "display_name": "Local development data sources",
        "capabilities": ["verify", "discover"],
        "setup": ["Builtin local binding.", "Files stay in application storage."],
        "restrictions": ["Uploads remain size-bounded and workspace-scoped."],
    },
    {
        "provider_type": "synthetic",
        "display_name": "Synthetic demonstration catalog",
        "capabilities": ["discover", "inspect", "verify", "semantic_query", "preview", "operations_observe"],
        "setup": ["Available for labelled demonstration workspaces."],
        "restrictions": ["Never substitutes for Azure.", "Must remain labelled synthetic."],
    },
)

ONBOARDING_STEPS = (
    ("workspace", "Create workspace", True),
    ("template", "Choose a template or blank configuration", False),
    ("modules", "Configure relevant modules", False),
    ("connections", "Register or select authorized data connections", False),
    ("datasets", "Register datasets", True),
    ("ontology", "Define or configure business ontology", True),
    ("publish", "Publish valid semantic definitions", True),
    ("views", "Configure initial analytical views", False),
)


class CustomizationService:
    def __init__(
        self,
        session: Session,
        workspaces: WorkspaceService,
        datasets: DatasetService,
        ontology: OntologyService,
        intelligence: IntelligenceService,
        entities: EntityService,
        operations: OperationsService,
        investigations: InvestigationService,
        integrations: IntegrationService,
        governance: GovernanceService,
        settings: Settings,
    ) -> None:
        self.session = session
        self.workspaces = workspaces
        self.datasets = datasets
        self.ontology = ontology
        self.intelligence = intelligence
        self.entities = entities
        self.operations = operations
        self.investigations = investigations
        self.integrations = integrations
        self.governance = governance
        self.settings = settings

    def dashboard(self, workspace_id: str) -> DashboardResponse:
        detail = self.workspaces.get(workspace_id)
        widgets = detail.user_preferences.dashboard.widgets or detail.configuration.dashboard.widgets
        results = [self._widget(detail.id, widget) for widget in widgets]
        return DashboardResponse(
            workspace_id=detail.id,
            widgets=results,
            configuration_source=detail.user_preferences.source,
        )

    def onboarding(self, workspace_id: str) -> OnboardingResponse:
        detail = self.workspaces.get(workspace_id)
        skipped = set(detail.configuration.onboarding.skipped_steps)
        datasets, _stats = self.datasets.catalog(workspace_id)
        connections = self.integrations.list_connections(workspace_id)
        ontology = self.ontology.get_document(workspace_id)
        context = self.ontology.context(workspace_id)
        views = self.intelligence.list_views(workspace_id)
        enabled_optional = [module.id for module in detail.modules if module.enabled and not module.mandatory]
        facts = {
            "workspace": True,
            "template": bool(detail.configuration.template_id),
            "modules": bool(enabled_optional) or detail.configuration.template_id == "blank",
            "connections": any(item.status == "operational" for item in connections),
            "datasets": len(datasets) > 0,
            "ontology": bool(ontology.entities),
            "publish": context.status == "published",
            "views": bool(views),
        }
        details = {
            "workspace": "Workspace identity is persisted.",
            "template": (
                f"Template {detail.configuration.template_id} is recorded."
                if facts["template"]
                else "No template is recorded. Blank configuration is allowed."
            ),
            "modules": "Optional modules follow workspace configuration.",
            "connections": (
                "At least one connection has been verified."
                if facts["connections"]
                else "No verified connection is available. Registration alone is not connectivity."
            ),
            "datasets": (
                f"{len(datasets)} dataset(s) are registered."
                if facts["datasets"]
                else "No datasets are registered."
            ),
            "ontology": (
                "Ontology object types exist in the working draft or published revision."
                if facts["ontology"]
                else "No ontology objects are defined."
            ),
            "publish": (
                f"Published ontology revision {context.published_revision} is available."
                if facts["publish"]
                else "Semantic definitions are not published."
            ),
            "views": (
                "Saved analytical views or entity segments are present."
                if facts["views"]
                else "No saved analytical views or entity segments are recorded."
            ),
        }
        hrefs = {
            "workspace": "settings",
            "template": "settings",
            "modules": "settings",
            "connections": "data/connections",
            "datasets": "data/hub",
            "ontology": "data/ontology",
            "publish": "data/ontology",
            "views": "overview",
        }
        steps: list[OnboardingStep] = []
        for step_id, title, essential in ONBOARDING_STEPS:
            if facts[step_id]:
                status = "complete"
            elif step_id in skipped and not essential:
                status = "skipped"
            elif step_id in skipped and essential:
                status = "incomplete"
            else:
                status = "incomplete"
            steps.append(
                OnboardingStep(
                    id=step_id,
                    title=title,
                    status=status,  # type: ignore[arg-type]
                    detail=details[step_id],
                    href=hrefs[step_id],
                    essential=essential,
                )
            )
        ready = all(step.status == "complete" for step in steps if step.essential)
        return OnboardingResponse(
            workspace_id=detail.id,
            ready=ready,
            dismissed=detail.configuration.onboarding.dismissed,
            steps=steps,
        )

    def saved_views(self, workspace_id: str) -> SavedViewsResponse:
        detail = self.workspaces.get(workspace_id)
        views: list[SavedBusinessView] = []
        for item in self.intelligence.list_views(workspace_id):
            stale = not item.uses_current_revision
            views.append(
                SavedBusinessView(
                    id=item.id,
                    kind="analytical_view",
                    name=item.name,
                    workspace_id=item.workspace_id,
                    ontology_revision_id=item.ontology_revision_id,
                    uses_current_revision=item.uses_current_revision,
                    stale=stale,
                    notes=["Pinned ontology revision is no longer current."] if stale else [],
                    href=f"/w/{detail.slug}/intelligence",
                )
            )
        for item in self.entities.list_segments(workspace_id):
            stale = (not item.uses_current_revision) or (not item.compatible)
            notes = list(item.compatibility_notes)
            if not item.uses_current_revision:
                notes.append("Pinned ontology revision is no longer current.")
            views.append(
                SavedBusinessView(
                    id=item.id,
                    kind="entity_segment",
                    name=item.name,
                    workspace_id=item.workspace_id,
                    ontology_revision_id=item.ontology_revision_id,
                    uses_current_revision=item.uses_current_revision,
                    stale=stale,
                    notes=notes,
                    href=f"/w/{detail.slug}/customers",
                )
            )
        return SavedViewsResponse(workspace_id=detail.id, views=views)

    def integration_hub(self, workspace_id: str) -> IntegrationHubResponse:
        detail = self.workspaces.get(workspace_id)
        bindings = self.integrations.list_bindings()
        connections = self.integrations.list_connections(workspace_id)
        items: list[IntegrationHubItem] = []
        for catalog in PROVIDER_CATALOG:
            provider = catalog["provider_type"]
            provider_bindings = [item for item in bindings if item.provider_type == provider]
            provider_connections = [item for item in connections if item.provider_type == provider]
            status, verified, last_verified = _provider_status(provider_bindings, provider_connections)
            setup = list(catalog["setup"])
            if not provider_bindings:
                setup.append("No operator binding is registered for this provider.")
            items.append(
                IntegrationHubItem(
                    provider_type=provider,
                    display_name=catalog["display_name"],
                    supported_capabilities=list(catalog["capabilities"]),
                    configuration_status=status,  # type: ignore[arg-type]
                    verified_connectivity=verified,
                    last_verified_at=last_verified,
                    workspace_connections=[
                        {
                            "id": item.id,
                            "name": item.name,
                            "status": item.status,
                            "enabled": item.enabled,
                            "readiness": [entry.model_dump(mode="json") for entry in item.readiness],
                        }
                        for item in provider_connections
                    ],
                    authorized_operations=sorted({cap for item in provider_connections for cap in item.capabilities}),
                    restrictions=list(catalog["restrictions"]),
                    setup_requirements=setup,
                    binding_ids=[item.id for item in provider_bindings],
                )
            )
        return IntegrationHubResponse(
            workspace_id=detail.id,
            live_integrations_enabled=self.settings.live_integrations_enabled,
            providers=items,
            extension_notes=[
                "New providers must implement the IntegrationAdapter contract and an operator binding.",
                "Workspace users cannot register arbitrary hosts, credentials or executable connectors.",
                "Future providers are documented; they are not loaded dynamically.",
            ],
        )

    def _widget(self, workspace_id: str, widget: DashboardWidget) -> WidgetResult:
        title = widget.title or {
            "metric": "Published metric",
            "metric_breakdown": "Metric breakdown",
            "quality_summary": "Data quality",
            "connection_summary": "Connections",
            "recent_investigations": "Investigations",
            "pending_approvals": "Pending approvals",
        }.get(widget.type, widget.type.replace("_", " "))
        try:
            if widget.type == "metric":
                return self._metric_widget(workspace_id, widget, title, breakdown=False)
            if widget.type == "metric_breakdown":
                return self._metric_widget(workspace_id, widget, title, breakdown=True)
            if widget.type == "quality_summary":
                quality = self.operations.quality(workspace_id)
                if quality.datasets_total == 0:
                    return WidgetResult(
                        id=widget.id,
                        type=widget.type,
                        title=title or "Data quality",
                        status="unavailable",
                        message="No datasets are registered, so quality cannot be summarized.",
                    )
                return WidgetResult(
                    id=widget.id,
                    type=widget.type,
                    title=title or "Data quality",
                    status="ok",
                    provenance="locally_observed",
                    payload={
                        "datasets_total": quality.datasets_total,
                        "rules_failed": quality.rules_failed,
                        "rules_passed": quality.rules_passed,
                        "rules_not_evaluated": quality.rules_not_evaluated,
                    },
                )
            if widget.type == "connection_summary":
                connections = self.integrations.list_connections(workspace_id)
                if not connections:
                    return WidgetResult(
                        id=widget.id,
                        type=widget.type,
                        title=title or "Connections",
                        status="unavailable",
                        message="No workspace connections are registered.",
                    )
                counts: dict[str, int] = {}
                for item in connections:
                    counts[item.status] = counts.get(item.status, 0) + 1
                return WidgetResult(
                    id=widget.id,
                    type=widget.type,
                    title=title or "Connections",
                    status="ok",
                    payload={"total": len(connections), "by_status": counts},
                )
            if widget.type == "recent_investigations":
                listing = self.investigations.list_investigations(workspace_id)
                if listing.total == 0:
                    return WidgetResult(
                        id=widget.id,
                        type=widget.type,
                        title=title or "Investigations",
                        status="empty",
                        message="No investigations are recorded in this workspace.",
                    )
                return WidgetResult(
                    id=widget.id,
                    type=widget.type,
                    title=title or "Investigations",
                    status="ok",
                    payload={
                        "open_count": listing.open_count,
                        "items": [item.model_dump(mode="json") for item in listing.investigations[:5]],
                    },
                )
            if widget.type == "pending_approvals":
                listing = self.governance.list_proposals(workspace_id, status="pending_approval")
                return WidgetResult(
                    id=widget.id,
                    type=widget.type,
                    title=title or "Pending approvals",
                    status="ok" if listing.total else "empty",
                    message=None if listing.total else "No proposals are waiting for approval.",
                    payload={
                        "total": listing.total,
                        "items": [item.model_dump(mode="json") for item in listing.proposals[:5]],
                    },
                )
        except Exception:
            return WidgetResult(
                id=widget.id,
                type=widget.type,
                title=title,
                status="unavailable",
                message="This widget could not be calculated from current workspace services.",
            )
        return WidgetResult(
            id=widget.id,
            type=widget.type,
            title=title,
            status="unavailable",
            message="Unsupported widget.",
        )

    def _metric_widget(self, workspace_id: str, widget: DashboardWidget, title: str, *, breakdown: bool) -> WidgetResult:
        context = self.ontology.context(workspace_id)
        if context.status != "published":
            return WidgetResult(
                id=widget.id,
                type=widget.type,
                title=title,
                status="unavailable",
                message="Publish an ontology revision before calculating metrics.",
            )
        metrics = self.intelligence.list_metrics(workspace_id, context.ontology_revision_id)
        metric = None
        if widget.metric_id:
            metric = next((item for item in metrics if item.id == widget.metric_id), None)
            if metric is None:
                return WidgetResult(
                    id=widget.id,
                    type=widget.type,
                    title=title,
                    status="stale",
                    message="The configured metric is not in the current published revision.",
                )
        elif metrics:
            metric = next((item for item in metrics if item.slug == "total-booking-records"), None)
            if metric is None:
                metric = next((item for item in metrics if item.executable), metrics[0])
        if metric is None:
            return WidgetResult(
                id=widget.id,
                type=widget.type,
                title=title,
                status="unavailable",
                message="No published metrics are available.",
            )
        query = AnalyticalQuery(metric_id=metric.id, ontology_revision_id=context.ontology_revision_id)
        if breakdown:
            dimension = next((item for item in metric.compatible_dimensions if item.semantic_type == "category"), None)
            if dimension is not None:
                query.group_by_property_ids = [dimension.id]
                query.limit = 8
            elif metric.compatible_date_properties:
                query.date_property_id = metric.compatible_date_properties[0].id
                query.time_granularity = "month"
            else:
                return WidgetResult(
                    id=widget.id,
                    type=widget.type,
                    title=metric.name,
                    status="unavailable",
                    message="This metric has no published category or date to break it down by.",
                )
        result = self.intelligence.query(workspace_id, query)
        if result.status == "ok":
            status = "ok"
            message = None
        elif result.status in {"incomplete_definition", "definition_only"}:
            status = "unavailable"
            message = "Definition only"
        else:
            status = "unavailable"
            message = result.message or result.status.replace("_", " ")
        return WidgetResult(
            id=widget.id,
            type=widget.type,
            title=widget.title or (f"{metric.name} breakdown" if breakdown else metric.name),
            status=status,  # type: ignore[arg-type]
            message=message,
            provenance=result.execution_mode,
            payload=result.model_dump(mode="json"),
        )


def _provider_status(bindings, connections) -> tuple[str, str, str | None]:
    if not bindings and not connections:
        return "not_configured", "not_configured", None
    if not connections:
        configured = any(item.configured for item in bindings)
        return ("not_configured" if not configured else "registered_unverified"), "unverified", None
    if all(not item.enabled or item.status == "disabled" for item in connections):
        last = next((item.last_verified_at.isoformat() if item.last_verified_at else None for item in connections), None)
        return "disabled", "disabled", last
    operational = [item for item in connections if item.status == "operational"]
    degraded = [item for item in connections if item.status in {"degraded", "unavailable"}]
    unverified = [item for item in connections if item.status in {"unverified", "verifying", "not_configured"}]
    last = None
    stamps = [item.last_verified_at for item in connections if item.last_verified_at]
    if stamps:
        last = max(stamps).isoformat()
    if operational and not degraded:
        return "connected_verified", "operational", last
    if degraded and not operational:
        return "unavailable" if any(item.status == "unavailable" for item in degraded) else "degraded", degraded[0].status, last
    if unverified and not operational:
        return "registered_unverified", "unverified", last
    if operational and degraded:
        return "degraded", "degraded", last
    return "registered_unverified", connections[0].status, last
