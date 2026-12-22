"""Run Alembic migrations against the configured application database."""
from __future__ import annotations

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Engine

from app.config import REPO_ROOT


class IncompatibleSchema(RuntimeError):
    """The database was migrated by a newer release than this one."""


def alembic_config(database_url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    # Passed as an attribute: ConfigParser would choke on "%" in an encoded password.
    cfg.attributes["database_url"] = database_url
    return cfg


def head_revision() -> str:
    return str(ScriptDirectory.from_config(alembic_config("")).get_current_head())


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def upgrade(database_url: str, revision: str = "head") -> None:
    """Fail closed when the schema is unknown, e.g. after rolling back only the image."""
    cfg = alembic_config(database_url)
    known = {item.revision for item in ScriptDirectory.from_config(cfg).walk_revisions()}
    engine = create_engine(database_url, poolclass=pool.NullPool)
    current = current_revision(engine)
    if current is not None and current not in known:
        raise IncompatibleSchema(
            f"Database schema {current} is newer than this release. Deploy the matching release or restore a backup."
        )
    command.upgrade(cfg, revision)


def upgrade_head(database_url: str) -> None:
    upgrade(database_url)
