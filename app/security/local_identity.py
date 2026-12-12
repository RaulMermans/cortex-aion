"""Server-controlled local development identity. Request headers are not trusted."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from app.config import Settings
from app.db.models import IdentityRecord, MembershipRecord
from app.db.session import session_scope
from app.workspaces.errors import WorkspaceForbidden
from app.workspaces.models import WorkspaceRole

ROLE_RANK: dict[str, int] = {"viewer": 1, "editor": 2, "owner": 3}


@dataclass(frozen=True)
class LocalIdentity:
    id: str
    display_name: str


def resolve_local_identity(settings: Settings) -> LocalIdentity:
    """Identity comes from process configuration, never from the request body."""
    return LocalIdentity(id=settings.local_identity_id, display_name=settings.local_identity_name)


def ensure_identity(identity: LocalIdentity) -> None:
    with session_scope() as session:
        row = session.get(IdentityRecord, identity.id)
        if row is None:
            session.add(IdentityRecord(id=identity.id, display_name=identity.display_name))
        elif row.display_name != identity.display_name:
            row.display_name = identity.display_name


def membership_role(workspace_id: str, identity_id: str) -> str | None:
    with session_scope() as session:
        row = session.scalar(
            select(MembershipRecord).where(
                MembershipRecord.workspace_id == workspace_id,
                MembershipRecord.identity_id == identity_id,
            )
        )
        return None if row is None else row.role


def require_role(workspace_id: str, identity_id: str, minimum: WorkspaceRole) -> str:
    role = membership_role(workspace_id, identity_id)
    if role is None or ROLE_RANK.get(role, 0) < ROLE_RANK[minimum]:
        raise WorkspaceForbidden("Local identity is not authorized for this workspace operation.")
    return role
