from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class OntologyError(WorkspaceError):
    code = "ontology_error"


class OntologyNotFound(OntologyError):
    status_code = 404
    code = "ontology_not_found"


class EntityNotFound(OntologyError):
    status_code = 404
    code = "entity_not_found"


class RelationshipNotFound(OntologyError):
    status_code = 404
    code = "relationship_not_found"


class MetricNotFound(OntologyError):
    status_code = 404
    code = "metric_not_found"


class RevisionNotFound(OntologyError):
    status_code = 404
    code = "revision_not_found"


class DuplicateOntologySlugError(OntologyError):
    status_code = 409
    code = "duplicate_ontology_slug"


class InvalidOntologyError(OntologyError):
    status_code = 422
    code = "invalid_ontology"


class PublishBlockedError(OntologyError):
    status_code = 409
    code = "publish_blocked"
