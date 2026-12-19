"""Authoritative platform module registry. Navigation and APIs must use this catalog."""
from __future__ import annotations

from app.modules.schemas import ModuleDefinition, WorkspaceModuleState
from app.workspaces.errors import UnsupportedModuleError

MODULES: tuple[ModuleDefinition, ...] = (
    ModuleDefinition(
        id="overview",
        display_name="Overview",
        description="Workspace identity, published KPIs and data readiness.",
        navigation_group="workspace",
        route="overview",
        icon="layout-dashboard",
        implementation_status="implemented",
        configurable=False,
        always_available=True,
    ),
    ModuleDefinition(
        id="intelligence",
        display_name="Intelligence",
        description="Published metrics, analytical exploration and saved views.",
        navigation_group="workspace",
        route="intelligence",
        icon="line-chart",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="customers",
        display_name="Entities",
        description="Published business objects, records, relationships and saved segments.",
        navigation_group="workspace",
        route="customers",
        icon="users",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="commerce",
        display_name="Commerce",
        description="Orders and catalog exploration. Not operational until later intelligence work.",
        navigation_group="workspace",
        route="commerce",
        icon="shopping-bag",
        implementation_status="planned",
    ),
    ModuleDefinition(
        id="investigations",
        display_name="Investigations",
        description="Workspace investigations, evidence, hypotheses and decision records.",
        navigation_group="workspace",
        route="investigations",
        icon="folder-search",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="data.hub",
        display_name="Data Hub",
        description="Workspace dataset catalog, local onboarding, schema, profile and contracts.",
        navigation_group="data",
        route="data/hub",
        icon="database",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="data.connections",
        display_name="Connections",
        description="Governed integration control plane for authorized enterprise connections.",
        navigation_group="data",
        route="data/connections",
        icon="plug",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="data.ontology",
        display_name="Ontology",
        description="Business entity types, mappings, relationships and semantic metrics.",
        navigation_group="data",
        route="data/ontology",
        icon="network",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="data.pipelines",
        display_name="Pipelines",
        description="Registered pipelines, run evidence, topology and provider availability.",
        navigation_group="data",
        route="data/pipelines",
        icon="git-branch",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="data.quality",
        display_name="Data Quality",
        description="Contract results, lineage, freshness and operational alerts.",
        navigation_group="data",
        route="data/quality",
        icon="activity",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="agent",
        display_name="Aion Agent",
        description="Application conversation workspace and context for the future Microsoft Foundry agent.",
        navigation_group="agentic",
        route="agent",
        icon="bot",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="automations",
        display_name="Governance",
        description="Enabled actions, connection restrictions and recent governance activity.",
        navigation_group="agentic",
        route="automations",
        icon="workflow",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="approvals",
        display_name="Approvals",
        description="Review, validate and decide on proposed workspace actions.",
        navigation_group="agentic",
        route="approvals",
        icon="clipboard-check",
        implementation_status="implemented",
    ),
    ModuleDefinition(
        id="settings",
        display_name="Settings",
        description="Workspace configuration, modules and local system status.",
        navigation_group="agentic",
        route="settings",
        icon="settings",
        implementation_status="implemented",
        configurable=False,
        always_available=True,
    ),
)

_BY_ID = {module.id: module for module in MODULES}
CORE_MODULE_IDS = ("overview", "settings")


def get_module(module_id: str) -> ModuleDefinition:
    module = _BY_ID.get(module_id)
    if module is None:
        raise UnsupportedModuleError(module_id)
    return module


def validate_enabled_modules(module_ids: list[str]) -> list[str]:
    unknown = [module_id for module_id in module_ids if module_id not in _BY_ID]
    if unknown:
        raise UnsupportedModuleError(unknown[0])
    ordered = [module.id for module in MODULES if module.id in set(module_ids)]
    for core in CORE_MODULE_IDS:
        if core not in ordered:
            ordered.insert(0 if core == "overview" else len(ordered), core)
    # keep registry order
    return [module.id for module in MODULES if module.id in set(ordered)]


def module_states(enabled_ids: list[str], *, provider_missing: set[str] | None = None) -> list[WorkspaceModuleState]:
    enabled = set(validate_enabled_modules(enabled_ids))
    missing = provider_missing or set()
    states: list[WorkspaceModuleState] = []
    for module in MODULES:
        is_enabled = module.id in enabled or module.always_available
        availability: str
        reason = None
        if not is_enabled:
            availability = "disabled"
            reason = "Disabled in workspace configuration."
        elif any(cap in missing for cap in module.required_capabilities):
            availability = "unavailable"
            reason = "Required provider is not connected."
        elif module.implementation_status == "planned":
            availability = "planned"
            reason = "Module is on the product roadmap and is not operational."
        else:
            availability = "enabled"
        states.append(
            WorkspaceModuleState(
                id=module.id,
                display_name=module.display_name,
                description=module.description,
                navigation_group=module.navigation_group,
                route=module.route,
                icon=module.icon,
                implementation_status=module.implementation_status,
                enabled=is_enabled,
                configurable=module.configurable,
                always_available=module.always_available,
                availability=availability,  # type: ignore[arg-type]
                availability_reason=reason,
            )
        )
    return states
