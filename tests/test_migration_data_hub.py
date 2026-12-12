from __future__ import annotations

from pathlib import Path

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from app.config import load_settings
from app.db.migrate import alembic_config
from app.db.session import reset_engine
from app.main import app


def test_upgrade_from_sprint_02_preserves_workspaces(tmp_path, monkeypatch):
    db = tmp_path / "upgrade.sqlite"
    url = f"sqlite:///{db}"
    monkeypatch.setenv("CORTEX_DATABASE_URL", url)
    monkeypatch.setenv("CORTEX_DATA_STORAGE_PATH", str(tmp_path / "files"))
    monkeypatch.setenv("CORTEX_SEED_ON_STARTUP", "0")
    reset_engine()
    cfg = alembic_config(url)
    command.upgrade(cfg, "0001_workspace_engine")
    engine = create_engine(url)
    config_json = (
        '{"enabled_modules":["overview","settings"],'
        '"data_provider":{"kind":"not_configured"},'
        '"agent_provider":{"kind":"not_configured"},'
        '"metadata":{},"preferences":{"default_landing":"overview"},"version":1}'
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO identities (id, display_name, created_at) VALUES "
            "('dev-local-owner', 'Local developer', '2026-12-11T00:00:00Z')"
        )
        conn.exec_driver_sql(
            "INSERT INTO workspaces (id, slug, name, industry, kind, status, icon, accent_color, "
            "configuration_version, configuration_json, created_at, updated_at) VALUES "
            "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "keep-me",
                "Keep Me",
                "general",
                "general",
                "active",
                "building",
                "#0f766e",
                1,
                config_json,
                "2026-12-11T00:00:00Z",
                "2026-12-11T00:00:00Z",
            ),
        )
        conn.exec_driver_sql(
            "INSERT INTO workspace_memberships (workspace_id, identity_id, role) VALUES (?, ?, ?)",
            ("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "dev-local-owner", "owner"),
        )
        conn.exec_driver_sql(
            "INSERT INTO preferences (identity_id, preferred_workspace_id) VALUES (?, ?)",
            ("dev-local-owner", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
        )
    engine.dispose()
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "data_sources",
        "datasets",
        "dataset_versions",
        "dataset_columns",
        "data_profiles",
        "data_contracts",
        "ontologies",
        "ontology_entity_types",
        "pipeline_definitions",
        "pipeline_runs",
        "freshness_policies",
    } <= tables
    with engine.begin() as conn:
        name = conn.execute(text("SELECT name FROM workspaces WHERE slug='keep-me'")).scalar_one()
        assert name == "Keep Me"
        pref = conn.execute(text("SELECT preferred_workspace_id FROM preferences")).scalar_one()
        assert pref == "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    engine.dispose()
    reset_engine()
    monkeypatch.setenv("CORTEX_SEED_ON_STARTUP", "1")
    with TestClient(app) as client:
        listed = client.get("/api/v1/workspaces?include_archived=true").json()["workspaces"]
        slugs = {item["slug"] for item in listed}
        assert "keep-me" in slugs
        assert "retailsur" in slugs


def test_migrations_reproducible(tmp_path, monkeypatch):
    db = tmp_path / "cycle.sqlite"
    url = f"sqlite:///{db}"
    monkeypatch.setenv("CORTEX_DATABASE_URL", url)
    reset_engine()
    cfg = alembic_config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0001_workspace_engine")
    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "datasets" not in tables
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "datasets" in tables
    assert Path(db).exists()
    _ = load_settings
