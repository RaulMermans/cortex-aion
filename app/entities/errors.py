from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class EntityError(WorkspaceError):
    code = "entity_error"


class InvalidEntityQuery(EntityError):
    status_code = 422
    code = "invalid_entity_query"


class EntityNotFound(EntityError):
    status_code = 404
    code = "entity_not_found"


class RecordNotFound(EntityError):
    status_code = 404
    code = "entity_record_not_found"


class SegmentNotFound(EntityError):
    status_code = 404
    code = "entity_segment_not_found"


class DuplicateSegmentSlugError(EntityError):
    status_code = 409
    code = "duplicate_entity_segment_slug"
