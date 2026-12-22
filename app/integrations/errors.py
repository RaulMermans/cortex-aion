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


class ComputeUnavailable(IntegrationError):
    status_code = 503
    code = "compute_unavailable"


class ComputeNotPermitted(IntegrationError):
    status_code = 409
    code = "compute_not_permitted"


class ProviderTimeout(IntegrationError):
    status_code = 504
    code = "timeout"


class ProviderRateLimited(IntegrationError):
    status_code = 503
    code = "rate_limited"


def normalize_provider_error(exc: Exception) -> WorkspaceError:
    """SDK and HTTP messages can contain endpoints, tenant ids or tokens, so they are never passed on."""
    if isinstance(exc, WorkspaceError):
        return exc
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    name = type(exc).__name__
    if status in {401, 403} or name in {"ClientAuthenticationError", "CredentialUnavailableError"}:
        return AuthorizationDenied("Azure denied access for the application identity.")
    if status == 404:
        return AssetNotFound("The provider does not have this resource.")
    if status == 429:
        return ProviderRateLimited("The provider is rate limiting requests. Try again later.")
    if isinstance(exc, TimeoutError) or "Timeout" in name or isinstance(getattr(exc, "reason", None), TimeoutError):
        return ProviderTimeout("The provider did not answer in time.")
    if isinstance(exc, ValueError):
        return InvalidConnectionConfig("The provider request or response was not valid.")
    return ProviderUnavailable("The provider request failed.")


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
