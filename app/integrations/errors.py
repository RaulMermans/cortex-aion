from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class IntegrationError(WorkspaceError):
    code = "integration_error"


class ConnectionNotFound(IntegrationError):
    status_code = 404
    code = "connection_not_found"


class BindingNotFound(IntegrationError):
    status_code = 404
    code = "binding_not_found"


class AssetNotFound(IntegrationError):
    status_code = 404
    code = "asset_not_found"


class ConnectionDisabled(IntegrationError):
    status_code = 409
    code = "connection_disabled"


class AuthorizationDenied(IntegrationError):
    status_code = 403
    code = "authorization_denied"


class InvalidConnectionConfig(IntegrationError):
    status_code = 422
    code = "invalid_connection_config"


class CapabilityUnsupported(IntegrationError):
    status_code = 422
    code = "capability_unsupported"


class ProviderUnavailable(IntegrationError):
    status_code = 503
    code = "provider_unavailable"


class ComputeNotPermitted(IntegrationError):
    status_code = 409
    code = "compute_not_permitted"


FAILURE_CATEGORIES = (
    "not_configured",
    "authorization_denied",
    "resource_not_found",
    "timeout",
    "rate_limited",
    "compute_unavailable",
    "capability_unsupported",
    "invalid_configuration",
    "disabled",
)
