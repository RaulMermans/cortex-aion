from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class AgentError(WorkspaceError):
    code = "agent_error"


class ConversationNotFound(AgentError):
    status_code = 404
    code = "conversation_not_found"


class TurnNotFound(AgentError):
    status_code = 404
    code = "turn_not_found"


class InvalidAgentRequest(AgentError):
    status_code = 422
    code = "invalid_agent_request"


class DuplicateTurnError(AgentError):
    status_code = 409
    code = "duplicate_turn"


class ToolExecutionError(AgentError):
    status_code = 422
    code = "tool_execution_failed"


class UnknownToolError(AgentError):
    status_code = 404
    code = "unknown_tool"


class HarnessDisabledError(AgentError):
    status_code = 409
    code = "harness_disabled"


class ToolEndpointDisabledError(AgentError):
    status_code = 403
    code = "tool_endpoint_disabled"


class ToolLimitError(AgentError):
    status_code = 422
    code = "tool_limit_exceeded"
