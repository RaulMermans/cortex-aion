from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class GovernanceError(WorkspaceError):
    code = "governance_error"


class ActionNotFound(GovernanceError):
    status_code = 404
    code = "action_not_found"


class ProposalNotFound(GovernanceError):
    status_code = 404
    code = "proposal_not_found"


class InvalidProposal(GovernanceError):
    status_code = 422
    code = "invalid_proposal"


class InvalidProposalTransition(GovernanceError):
    status_code = 409
    code = "invalid_proposal_transition"


class ApprovalIntegrityError(GovernanceError):
    status_code = 409
    code = "approval_integrity"


class ExecutionBlocked(GovernanceError):
    status_code = 409
    code = "execution_blocked"
