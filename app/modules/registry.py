"""Authoritative platform module registry. Navigation and APIs must use this catalog."""
from __future__ import annotations

from app.modules.schemas import ModuleDefinition, WorkspaceModuleState
from app.workspaces.errors import InvalidWorkspaceError, UnsupportedModuleError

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
        mandatory=True,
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
        configurable=False,
        always_available=True,
        mandatory=True,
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
        configurable=False,
        always_available=True,
        mandatory=True,
    ),
    ModuleDefinition(
        id="approvals",
        display_name="Approvals",
        description="Review, validate and decide on proposed workspace actions.",
        navigation_group="agentic",
        route="approvals",
        icon="clipboard-check",
        implementation_status="implemented",
        configurable=False,
        always_available=True,
        mandatory=True,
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
        mandatory=True,
    ),
)

_BY_ID = {module.id: module for module in MODULES}
CORE_MODULE_IDS = ("overview", "settings")
MANDATORY_MODULE_IDS = tuple(module.id for module in MODULES if module.mandatory)
OPTIONAL_MODULE_IDS = tuple(module.id for module in MODULES if not module.mandatory)


def get_module(module_id: str) -> ModuleDefinition:
    module = _BY_ID.get(module_id)
    if module is None:
        raise UnsupportedModuleError(module_id)
    return module


def validate_enabled_modules(module_ids: list[str]) -> list[str]:
    unknown = [module_id for module_id in module_ids if module_id not in _BY_ID]
    if unknown:
        raise UnsupportedModuleError(unknown[0])
    enabled = set(module_ids)
    enabled.update(MANDATORY_MODULE_IDS)
    return [module.id for module in MODULES if module.id in enabled]


def validate_module_order(module_order: list[str] | None, enabled_ids: list[str]) -> list[str]:
    enabled = validate_enabled_modules(enabled_ids)
    if not module_order:
        return enabled
    unknown = [module_id for module_id in module_order if module_id not in _BY_ID]
    if unknown:
        raise UnsupportedModuleError(unknown[0])
    seen: list[str] = []
    for module_id in module_order:
        if module_id in enabled and module_id not in seen:
            seen.append(module_id)
    for module_id in enabled:
        if module_id not in seen:
            seen.append(module_id)
    return seen


def reject_mandatory_disable(requested_ids: list[str]) -> None:
    missing = [module_id for module_id in MANDATORY_MODULE_IDS if module_id not in set(requested_ids)]
    if missing:
        raise InvalidWorkspaceError(
            f"Mandatory modules cannot be hidden: {', '.join(missing)}."
        )


def module_states(
    enabled_ids: list[str],
    *,
    module_order: list[str] | None = None,
    provider_missing: set[str] | None = None,
) -> list[WorkspaceModuleState]:
    enabled = set(validate_enabled_modules(enabled_ids))
    ordered_ids = validate_module_order(module_order, list(enabled))
    remaining = [module.id for module in MODULES if module.id not in ordered_ids]
    missing = provider_missing or set()
    states: list[WorkspaceModuleState] = []
    for module_id in [*ordered_ids, *remaining]:
        module = _BY_ID[module_id]
        is_enabled = module.id in enabled or module.always_available or module.mandatory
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
                required_capabilities=list(module.required_capabilities),
                enabled=is_enabled,
                configurable=module.configurable,
                always_available=module.always_available,
                mandatory=module.mandatory,
                availability=availability,  # type: ignore[arg-type]
                availability_reason=reason,
            )
        )
    return states
