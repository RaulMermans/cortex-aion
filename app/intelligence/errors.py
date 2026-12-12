from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class IntelligenceError(WorkspaceError):
    code = "intelligence_error"


class InvalidAnalyticalQuery(IntelligenceError):
    status_code = 422
    code = "invalid_analytical_query"


class ViewNotFound(IntelligenceError):
    status_code = 404
    code = "analytical_view_not_found"


class DuplicateViewSlugError(IntelligenceError):
    status_code = 409
    code = "duplicate_view_slug"
