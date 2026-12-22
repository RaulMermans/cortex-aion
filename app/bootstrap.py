"""Application startup: migrations, local identity, idempotent seed."""
from __future__ import annotations

from app.config import Settings
from app.db.migrate import upgrade_head
from app.db.session import init_engine, session_scope
from app.persistence import check_persistence, initialization_lock
from app.security.local_identity import ensure_identity, resolve_local_identity
from app.datasets.seed import seed_data_hub
from app.ontology.seed import seed_ontologies
from app.investigations.seed import seed_investigations
from app.operations.seed import seed_operations
from app.workspaces.seed import seed_development_workspaces
from app.integrations.seed import seed_integrations
from app.governance.seed import seed_governance
from app.public_demo import prepare, publish


def bootstrap_application(settings: Settings) -> None:
    if settings.public_demo:
        prepare(settings)
    check_persistence(settings)
    engine = init_engine(settings.database_url)
    with initialization_lock(engine):
        upgrade_head(settings.database_url)
        identity = resolve_local_identity(settings)
        ensure_identity(identity)
        if settings.seed_on_startup:
            with session_scope() as session:
                seed_development_workspaces(session, identity, retailsur=not settings.public_demo)
                seed_data_hub(session, identity, settings)
                seed_ontologies(session, identity, settings)
                seed_operations(session, identity, settings)
                seed_investigations(session, identity, settings)
                seed_integrations(session, identity, settings)
                seed_governance(session, identity, settings)
    if settings.public_demo:
        publish(settings)
