"""Readiness from local checks and recorded observations. Never calls a provider."""
from __future__ import annotations

import logging
import os
from typing import Any

from sqlalchemy import select

from app.config import Settings
from app.db.migrate import current_revision, head_revision
from app.db.models import AgentTurnRecord, ConnectionObservationRecord
from app.db.session import get_engine, session_scope
from app.observability import log_event
from app.persistence import state_durability

logger = logging.getLogger("cortex.health")


def _last(session, observed, outcome, *where) -> dict[str, Any] | None:
    row = session.execute(select(observed, outcome).where(*where).order_by(observed.desc()).limit(1)).first()
    return None if row is None else {"observed_at": row[0].isoformat(), "outcome": row[1]}


def readiness(settings: Settings) -> dict[str, Any]:
    degraded: list[str] = []
    database: dict[str, Any] = {"status": "unavailable"}
    observed: dict[str, Any] = {"foundry": None, "integrations": None}
    try:
        engine = get_engine()
        revision, expected = current_revision(engine), head_revision()
        database = {
            "status": "ok" if revision == expected else "schema_mismatch",
            "backend": engine.dialect.name,
            "schema_revision": revision,
        }
        with session_scope() as session:
            observed["foundry"] = _last(
                session, AgentTurnRecord.started_at, AgentTurnRecord.status,
                AgentTurnRecord.provider_mode == "foundry",
            )
            observed["integrations"] = _last(
                session, ConnectionObservationRecord.observed_at, ConnectionObservationRecord.outcome,
            )
    except Exception as exc:
        database["status"] = "unavailable"
        log_event(logger, "database_unavailable", level=logging.ERROR, error=type(exc).__name__)
    storage_ok = settings.data_storage_path.is_dir() and os.access(settings.data_storage_path, os.R_OK | os.W_OK)
    if not storage_ok:
        degraded.append("dataset_storage_unavailable")
    durability = state_durability(settings)
    if durability == "ephemeral":
        degraded.append("application_state_is_ephemeral")
    if observed["foundry"] and observed["foundry"]["outcome"] == "failed":
        degraded.append("last_foundry_turn_failed")
    if observed["integrations"] and observed["integrations"]["outcome"] == "failed":
        degraded.append("last_integration_call_failed")
    status = "not_ready" if database["status"] != "ok" else "degraded" if degraded else "ready"
    return {
        "status": status,
        "database": database,
        "storage": {"status": "ok" if storage_ok else "unavailable", "durability": durability},
        "providers": {
            "foundry": {"configured": settings.foundry_configured, "last_observed": observed["foundry"]},
            "live_integrations": {"configured": settings.live_integrations_enabled, "last_observed": observed["integrations"]},
            "live_gold": {"configured": settings.retailsur_live_enabled},
        },
        "degraded": degraded,
    }
