"""Foundry-compatible function definitions exported from the application registry."""
from __future__ import annotations

from typing import Any

from app.agent.tools import TOOL_CATALOG
from app.config import CORE_FOUNDRY_TOOLS, Settings

# Copilot/prompt-agent harness rejects strict: true.
FOUNDRY_STRICT = False


def foundry_function_tools(toolset: str = "core") -> list[dict[str, Any]]:
    allowed = None if toolset == "all" else set(CORE_FOUNDRY_TOOLS)
    tools: list[dict[str, Any]] = []
    for item in TOOL_CATALOG:
        if allowed is not None and item.name not in allowed:
            continue
        schema = dict(item.input_schema)
        schema.setdefault("additionalProperties", False)
        tools.append(
            {
                "type": "function",
                "name": item.name,
                "description": item.description,
                "parameters": schema,
                "strict": FOUNDRY_STRICT,
            }
        )
    return tools


def foundry_tool_artifact(settings: Settings | None = None) -> dict[str, Any]:
    toolset = settings.foundry_toolset if settings else "core"
    return {
        "registration": "agent_definition_sdk_or_rest",
        "agent_definition": "prompt",
        "strict": FOUNDRY_STRICT,
        "toolset": toolset,
        "note": (
            "Register these function tools in a version of the named prompt agent using the Foundry SDK or REST API. "
            "Named-agent Responses requests must not include inline tools. "
            "Do not publish a new agent version from Git."
        ),
        "tools": foundry_function_tools(toolset),
        "all_tools": foundry_function_tools("all"),
    }
