from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import MembershipRecord, PreferenceRecord, WorkspaceRecord, WorkspaceUserPreferenceRecord, utcnow
from app.workspaces.errors import DuplicateSlugError, PersistenceError, WorkspaceNotFound


class WorkspaceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, *, include_archived: bool = False) -> list[WorkspaceRecord]:
        stmt = select(WorkspaceRecord).order_by(WorkspaceRecord.name.asc())
        if not include_archived:
            stmt = stmt.where(WorkspaceRecord.status == "active")
        return list(self.session.scalars(stmt))

    def get(self, workspace_id: str) -> WorkspaceRecord:
        row = self.session.get(WorkspaceRecord, workspace_id)
        if row is None:
            raise WorkspaceNotFound("Workspace not found.")
        return row

    def get_optional(self, workspace_id: str) -> Optional[WorkspaceRecord]:
        return self.session.get(WorkspaceRecord, workspace_id)

    def get_by_slug(self, slug: str) -> WorkspaceRecord:
        row = self.session.scalar(select(WorkspaceRecord).where(WorkspaceRecord.slug == slug))
        if row is None:
            raise WorkspaceNotFound("Workspace not found.")
        return row

    def get_by_seed_key(self, seed_key: str) -> Optional[WorkspaceRecord]:
        return self.session.scalar(select(WorkspaceRecord).where(WorkspaceRecord.seed_key == seed_key))

    def add(self, record: WorkspaceRecord) -> WorkspaceRecord:
        existing = self.session.scalar(select(WorkspaceRecord).where(WorkspaceRecord.slug == record.slug))
        if existing is not None:
            raise DuplicateSlugError(f"Workspace slug '{record.slug}' is already in use.")
        try:
            self.session.add(record)
            self.session.flush()
        except Exception as exc:  # pragma: no cover - driver-specific
            raise PersistenceError("Failed to persist workspace.") from exc
        return record

    def touch(self, record: WorkspaceRecord) -> None:
        record.updated_at = utcnow()

    def archive(self, record: WorkspaceRecord) -> WorkspaceRecord:
        record.status = "archived"
        record.archived_at = utcnow()
        self.touch(record)
        return record

    def restore(self, record: WorkspaceRecord) -> WorkspaceRecord:
        record.status = "active"
        record.archived_at = None
        self.touch(record)
        return record

    def membership(self, workspace_id: str, identity_id: str) -> Optional[MembershipRecord]:
        return self.session.scalar(
            select(MembershipRecord).where(
                MembershipRecord.workspace_id == workspace_id,
                MembershipRecord.identity_id == identity_id,
            )
        )

    def add_membership(self, workspace_id: str, identity_id: str, role: str) -> MembershipRecord:
        existing = self.membership(workspace_id, identity_id)
        if existing is not None:
            return existing
        row = MembershipRecord(workspace_id=workspace_id, identity_id=identity_id, role=role)
        self.session.add(row)
        self.session.flush()
        return row

    def get_preference(self, identity_id: str) -> Optional[PreferenceRecord]:
        return self.session.get(PreferenceRecord, identity_id)

    def set_preference(self, identity_id: str, workspace_id: Optional[str]) -> PreferenceRecord:
        row = self.get_preference(identity_id)
        if row is None:
            row = PreferenceRecord(identity_id=identity_id, preferred_workspace_id=workspace_id)
            self.session.add(row)
        else:
            row.preferred_workspace_id = workspace_id
        self.session.flush()
        return row

    def clear_preferred_if_matches(self, workspace_id: str) -> None:
        rows = self.session.scalars(
            select(PreferenceRecord).where(PreferenceRecord.preferred_workspace_id == workspace_id)
        )
        for row in rows:
            row.preferred_workspace_id = None

    def get_user_preferences(self, workspace_id: str, identity_id: str) -> Optional[WorkspaceUserPreferenceRecord]:
        return self.session.scalar(
            select(WorkspaceUserPreferenceRecord).where(
                WorkspaceUserPreferenceRecord.workspace_id == workspace_id,
                WorkspaceUserPreferenceRecord.identity_id == identity_id,
            )
        )

    def set_user_preferences(
        self,
        workspace_id: str,
        identity_id: str,
        preferences: dict,
    ) -> WorkspaceUserPreferenceRecord:
        row = self.get_user_preferences(workspace_id, identity_id)
        if row is None:
            row = WorkspaceUserPreferenceRecord(
                workspace_id=workspace_id,
                identity_id=identity_id,
                preferences_json=preferences,
            )
            self.session.add(row)
        else:
            row.preferences_json = preferences
            row.updated_at = utcnow()
        self.session.flush()
        return row
