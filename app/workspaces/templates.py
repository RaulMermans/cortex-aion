"""Versioned workspace templates. Starting points only — never datasets, agents or published ontology."""
from __future__ import annotations

from app.modules.registry import MANDATORY_MODULE_IDS, MODULES, validate_enabled_modules
from app.workspaces.models import CONFIGURATION_VERSION, TEMPLATE_REGISTRY_VERSION
from app.workspaces.schemas import (
    AgentProviderRef,
    DashboardConfiguration,
    DashboardWidget,
    DataProviderRef,
    OnboardingState,
    TemplateSummary,
    TerminologyOverrides,
    WorkspaceConfiguration,
    WorkspacePreferences,
)

GENERAL_MODULES = (
    "overview",
    "intelligence",
    "customers",
    "investigations",
    "data.hub",
    "data.connections",
    "data.ontology",
    "data.pipelines",
    "data.quality",
    "agent",
    "automations",
    "approvals",
    "settings",
)

TEMPLATE_MODULES: dict[str, tuple[str, ...]] = {
    "blank": MANDATORY_MODULE_IDS,
    "general": GENERAL_MODULES,
    "retail": tuple(module.id for module in MODULES),
    "hospitality": GENERAL_MODULES,
}

TERMINOLOGY_BY_INDUSTRY: dict[str, dict[str, str]] = {
    "retail": {
        "customer": "Customer",
        "transaction": "Sale",
        "location": "Store",
        "offering": "Product",
    },
    "hospitality": {
        "customer": "Guest",
        "transaction": "Booking",
        "location": "Property",
        "offering": "Service",
    },
    "general": {
        "customer": "Customer",
        "transaction": "Transaction",
        "location": "Location",
        "offering": "Offering",
    },
}


def default_terminology_for(industry: str) -> dict[str, str]:
    key = industry.strip().lower()
    if key in TERMINOLOGY_BY_INDUSTRY:
        return dict(TERMINOLOGY_BY_INDUSTRY[key])
    return dict(TERMINOLOGY_BY_INDUSTRY["general"])


def _widgets(*items: DashboardWidget) -> DashboardConfiguration:
    return DashboardConfiguration(widgets=list(items))


def default_dashboard_for(industry: str) -> DashboardConfiguration:
    key = industry.strip().lower()
    if key == "hospitality":
        return _widgets(
            DashboardWidget(id="metric-primary", type="metric"),
            DashboardWidget(id="metric-breakdown", type="metric_breakdown"),
            DashboardWidget(id="investigations", type="recent_investigations"),
            DashboardWidget(id="quality", type="quality_summary"),
            DashboardWidget(id="connections", type="connection_summary"),
            DashboardWidget(id="approvals", type="pending_approvals"),
        )
    if key == "blank":
        return _widgets(
            DashboardWidget(id="connections", type="connection_summary"),
            DashboardWidget(id="quality", type="quality_summary"),
            DashboardWidget(id="approvals", type="pending_approvals"),
        )
    return _widgets(
        DashboardWidget(id="metric-primary", type="metric"),
        DashboardWidget(id="metric-breakdown", type="metric_breakdown"),
        DashboardWidget(id="quality", type="quality_summary"),
        DashboardWidget(id="connections", type="connection_summary"),
        DashboardWidget(id="investigations", type="recent_investigations"),
        DashboardWidget(id="approvals", type="pending_approvals"),
    )


TEMPLATES: dict[str, TemplateSummary] = {
    "blank": TemplateSummary(
        id="blank",
        version=TEMPLATE_REGISTRY_VERSION,
        name="Blank enterprise workspace",
        description="Mandatory platform modules only. No fabricated datasets or ontology.",
        industry="general",
        recommended_modules=list(validate_enabled_modules(list(MANDATORY_MODULE_IDS))),
        terminology=TerminologyOverrides(**TERMINOLOGY_BY_INDUSTRY["general"]),
        dashboard=default_dashboard_for("blank"),
        suggested_source_categories=["local_files", "authorized_azure_reference"],
        onboarding_checklist=[
            "Confirm workspace identity",
            "Enable optional modules",
            "Register an authorized connection or local source",
            "Register datasets",
            "Define and publish ontology",
            "Configure Overview widgets",
        ],
        ontology_suggestions=[],
        synthetic_demo=False,
    ),
    "retail": TemplateSummary(
        id="retail",
        version=TEMPLATE_REGISTRY_VERSION,
        name="Retail and commerce",
        description="Retail navigation, terminology and dashboard defaults. Does not load RetailSur records.",
        industry="retail",
        recommended_modules=list(validate_enabled_modules(list(TEMPLATE_MODULES["retail"]))),
        terminology=TerminologyOverrides(**TERMINOLOGY_BY_INDUSTRY["retail"]),
        dashboard=default_dashboard_for("retail"),
        suggested_source_categories=["pos_transactions", "product_catalog", "store_locations"],
        onboarding_checklist=[
            "Confirm retail modules, including Commerce if needed",
            "Register authorized connections",
            "Register sales, product and location datasets",
            "Map Customer, Sale, Store and Product objects",
            "Publish metrics after mappings are valid",
            "Pin Overview metrics",
        ],
        ontology_suggestions=[
            {"concept": "customer", "suggested_name": "Customer"},
            {"concept": "transaction", "suggested_name": "Sale"},
            {"concept": "location", "suggested_name": "Store"},
            {"concept": "offering", "suggested_name": "Product"},
        ],
        synthetic_demo=False,
    ),
    "hospitality": TemplateSummary(
        id="hospitality",
        version=TEMPLATE_REGISTRY_VERSION,
        name="Hospitality and services",
        description="Hospitality navigation without Commerce. Does not create synthetic demonstration records.",
        industry="hospitality",
        recommended_modules=list(validate_enabled_modules(list(TEMPLATE_MODULES["hospitality"]))),
        terminology=TerminologyOverrides(**TERMINOLOGY_BY_INDUSTRY["hospitality"]),
        dashboard=default_dashboard_for("hospitality"),
        suggested_source_categories=["guest_profiles", "bookings", "properties", "services"],
        onboarding_checklist=[
            "Confirm hospitality modules",
            "Register authorized connections",
            "Register guest, booking and property datasets",
            "Map Guest, Booking, Property and Service objects",
            "Publish metrics after mappings are valid",
            "Pin Overview widgets",
        ],
        ontology_suggestions=[
            {"concept": "customer", "suggested_name": "Guest"},
            {"concept": "transaction", "suggested_name": "Booking"},
            {"concept": "location", "suggested_name": "Property"},
            {"concept": "offering", "suggested_name": "Service"},
        ],
        synthetic_demo=False,
    ),
    "general": TemplateSummary(
        id="general",
        version=TEMPLATE_REGISTRY_VERSION,
        name="General business",
        description="Compatibility preset used by earlier workspaces. Same engine as the named templates.",
        industry="general",
        recommended_modules=list(validate_enabled_modules(list(TEMPLATE_MODULES["general"]))),
        terminology=TerminologyOverrides(**TERMINOLOGY_BY_INDUSTRY["general"]),
        dashboard=default_dashboard_for("general"),
        suggested_source_categories=["local_files", "authorized_azure_reference"],
        onboarding_checklist=[
            "Confirm modules",
            "Register connections and datasets",
            "Publish ontology",
            "Configure Overview",
        ],
        ontology_suggestions=[],
        synthetic_demo=False,
    ),
}


def list_templates() -> list[TemplateSummary]:
    return [TEMPLATES[key] for key in ("blank", "retail", "hospitality", "general")]


def get_template(template_id: str) -> TemplateSummary:
    template = TEMPLATES.get(template_id)
    if template is None:
        raise KeyError(template_id)
    return template


def configuration_for_template(
    template: str,
    *,
    data_provider: DataProviderRef | None = None,
    enabled_modules: list[str] | None = None,
    industry: str | None = None,
) -> WorkspaceConfiguration:
    preset = get_template(template)
    modules = list(enabled_modules) if enabled_modules is not None else list(TEMPLATE_MODULES[template])
    modules = validate_enabled_modules(modules)
    resolved_industry = industry or preset.industry
    terminology = TerminologyOverrides(**default_terminology_for(resolved_industry if template == "blank" else preset.industry))
    if template != "blank":
        terminology = preset.terminology
    dashboard = default_dashboard_for("blank") if template == "blank" else preset.dashboard
    return WorkspaceConfiguration(
        version=CONFIGURATION_VERSION,
        enabled_modules=modules,
        module_order=modules,
        data_provider=data_provider or DataProviderRef(),
        agent_provider=AgentProviderRef(),
        metadata={"template": template},
        preferences=WorkspacePreferences(),
        terminology=terminology,
        dashboard=dashboard,
        onboarding=OnboardingState(),
        template_id=template,
        template_version=preset.version,
    )
