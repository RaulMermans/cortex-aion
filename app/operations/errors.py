from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class OperationsError(WorkspaceError):
    code = "operations_error"


class PipelineNotFound(OperationsError):
    status_code = 404
    code = "pipeline_not_found"


class PipelineRunNotFound(OperationsError):
    status_code = 404
    code = "pipeline_run_not_found"


class InvalidOperationsRequest(OperationsError):
    status_code = 422
    code = "invalid_operations_request"


class AlertNotFound(OperationsError):
    status_code = 404
    code = "operational_alert_not_found"


class FreshnessPolicyNotFound(OperationsError):
    status_code = 404
    code = "freshness_policy_not_found"
