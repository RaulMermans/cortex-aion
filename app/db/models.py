"""Application-state ORM models. Enterprise lakehouse data is never stored here."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class IdentityRecord(Base):
    __tablename__ = "identities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    memberships: Mapped[list[MembershipRecord]] = relationship(back_populates="identity")
    preference: Mapped[Optional[PreferenceRecord]] = relationship(back_populates="identity", uselist=False)


class WorkspaceRecord(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    industry: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)
    icon: Mapped[str] = mapped_column(String(32), nullable=False, default="building")
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#0f766e")
    short_label: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    configuration_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    configuration_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    seed_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    memberships: Mapped[list[MembershipRecord]] = relationship(back_populates="workspace")


class MembershipRecord(Base):
    __tablename__ = "workspace_memberships"
    __table_args__ = (UniqueConstraint("workspace_id", "identity_id", name="uq_membership"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)

    workspace: Mapped[WorkspaceRecord] = relationship(back_populates="memberships")
    identity: Mapped[IdentityRecord] = relationship(back_populates="memberships")


class PreferenceRecord(Base):
    __tablename__ = "preferences"

    identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), primary_key=True)
    preferred_workspace_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("workspaces.id"),
        nullable=True,
    )

    identity: Mapped[IdentityRecord] = relationship(back_populates="preference")
