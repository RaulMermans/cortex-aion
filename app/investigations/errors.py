from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class InvestigationError(WorkspaceError):
    code = "investigation_error"


class InvestigationNotFound(InvestigationError):
    status_code = 404
    code = "investigation_not_found"


class EvidenceNotFound(InvestigationError):
    status_code = 404
    code = "evidence_not_found"


class HypothesisNotFound(InvestigationError):
    status_code = 404
    code = "hypothesis_not_found"


class FindingNotFound(InvestigationError):
    status_code = 404
    code = "finding_not_found"


class DecisionNotFound(InvestigationError):
    status_code = 404
    code = "decision_not_found"


class FollowUpNotFound(InvestigationError):
    status_code = 404
    code = "follow_up_not_found"


class InvalidInvestigationRequest(InvestigationError):
    status_code = 422
    code = "invalid_investigation"


class InvalidLifecycleTransition(InvestigationError):
    status_code = 422
    code = "invalid_lifecycle_transition"


class EvidenceResolutionError(InvestigationError):
    status_code = 422
    code = "evidence_resolution_failed"
