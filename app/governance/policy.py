"""Deterministic application policy. Not an IAM or policy language."""
from __future__ import annotations

from typing import Any, Optional

from app.governance.registry import ACTIONS, RegisteredAction, get_action
from app.governance.schemas import PolicyCheck, PolicyDecision


def evaluate_policy(
    action: RegisteredAction | str,
    *,
    workspace_enabled_actions: Optional[list[str]],
    matching_connections: list[dict[str, Any]],
) -> PolicyDecision:
    if isinstance(action, str):
        try:
            action = get_action(action)
        except Exception:
            return PolicyDecision(
                action_id=action,
                can_propose=False,
                can_approve=False,
                can_dry_run=False,
                can_execute=False,
                deny_by_default=True,
                restrictions=["Unknown action."],
                checks=[PolicyCheck(code="unknown_action", passed=False, detail="Action is not in the registry.")],
            )

    checks: list[PolicyCheck] = []
    restrictions: list[str] = []

    enabled_check = action.enabled and action.kind != "unsupported"
    checks.append(
        PolicyCheck(
            code="action_enabled",
            passed=enabled_check,
            detail="Action is enabled in the registry." if enabled_check else "Action is disabled or unsupported.",
        )
    )
    if not enabled_check:
        restrictions.append("Action is not enabled.")

    allowlist = workspace_enabled_actions
    if allowlist is not None:
        listed = action.id in allowlist
        checks.append(
            PolicyCheck(
                code="workspace_enablement",
                passed=listed,
                detail="Workspace allowlist includes this action." if listed else "Workspace allowlist excludes this action.",
            )
        )
        if not listed:
            restrictions.append("Workspace policy does not enable this action.")
    else:
        checks.append(
            PolicyCheck(
                code="workspace_enablement",
                passed=True,
                detail="Workspace uses default enablement for registered actions.",
            )
        )

    capability_ok = True
    if action.required_capabilities:
        capability_ok = any(
            conn.get("enabled")
            and set(action.required_capabilities).issubset(set(conn.get("capabilities") or []))
            and (not action.required_provider_types or conn.get("provider_type") in action.required_provider_types)
            for conn in matching_connections
        )
        checks.append(
            PolicyCheck(
                code="connection_capability",
                passed=capability_ok,
                detail=(
                    "An enabled connection satisfies required capabilities."
                    if capability_ok
                    else "No enabled connection provides the required capabilities."
                ),
            )
        )
        if not capability_ok:
            restrictions.append("Required provider connection is missing or disabled.")

    external = action.execution_category != "application_local"
    checks.append(
        PolicyCheck(
            code="external_execution",
            passed=not external,
            detail=(
                "Application-local execution is eligible after approval."
                if not external
                else "External Azure execution is globally restricted."
            ),
        )
    )
    if external:
        restrictions.append("External execution is not available in this application.")

    approval_required = action.requires_approval or action.risk == "high"
    checks.append(
        PolicyCheck(
            code="approval_required",
            passed=True,
            detail="Human approval is required before any local execution." if approval_required else "Approval is optional.",
        )
    )

    can_propose = enabled_check and (allowlist is None or action.id in allowlist) and capability_ok
    can_dry_run = can_propose and action.supports_dry_run
    can_approve = can_propose and approval_required
    can_execute = can_propose and not external and action.execution_category == "application_local"

    if not can_propose and "Denied by default." not in restrictions:
        restrictions.append("Denied by default until every policy check passes.")

    return PolicyDecision(
        action_id=action.id,
        can_propose=can_propose,
        can_approve=can_approve,
        can_dry_run=can_dry_run,
        can_execute=can_execute,
        deny_by_default=True,
        restrictions=restrictions,
        checks=checks,
        risk=action.risk,
        requires_approval=approval_required,
        execution_category=action.execution_category,
    )


def default_enabled_action_ids() -> list[str]:
    return [item.id for item in ACTIONS if item.enabled]
