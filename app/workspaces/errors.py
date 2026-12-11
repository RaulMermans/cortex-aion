from __future__ import annotations


class WorkspaceError(Exception):
    status_code = 400
    code = "workspace_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class WorkspaceNotFound(WorkspaceError):
    status_code = 404
    code = "workspace_not_found"


class DuplicateSlugError(WorkspaceError):
    status_code = 409
    code = "duplicate_slug"


class InvalidWorkspaceError(WorkspaceError):
    status_code = 422
    code = "invalid_workspace"


class UnsupportedModuleError(WorkspaceError):
    status_code = 422
    code = "unsupported_module"

    def __init__(self, module_id: str) -> None:
        super().__init__(f"Unsupported module: {module_id}")
        self.module_id = module_id


class ArchivedWorkspaceError(WorkspaceError):
    status_code = 409
    code = "workspace_archived"


class WorkspaceForbidden(WorkspaceError):
    status_code = 403
    code = "workspace_forbidden"


class PersistenceError(WorkspaceError):
    status_code = 500
    code = "persistence_failure"
