from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def test_migrations_and_seed_create_stable_workspaces():
    with TestClient(app) as client:
        response = client.get("/api/v1/workspaces")
        assert response.status_code == 200
        body = response.json()
        assert body["persistence"] == "sqlite"
        slugs = {item["slug"] for item in body["workspaces"]}
        assert slugs == {RETAILSUR_SLUG, HORIZON_SLUG}
        assert "nyc311" not in slugs
        retail = next(item for item in body["workspaces"] if item["slug"] == RETAILSUR_SLUG)
        assert retail["industry"] == "retail"
        assert retail["kind"] == "enterprise"
        horizon = next(item for item in body["workspaces"] if item["slug"] == HORIZON_SLUG)
        assert horizon["kind"] == "synthetic"
        assert horizon["industry"] == "hospitality"


def test_seed_is_idempotent_and_preserves_user_edits():
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        patched = client.patch(
            f"/api/v1/workspaces/{retail['id']}",
            json={"name": "RetailSur Group", "description": "User-edited description"},
        )
        assert patched.status_code == 200
        assert patched.json()["name"] == "RetailSur Group"
    with TestClient(app) as client:
        again = client.get("/api/v1/workspaces/slug/retailsur").json()
        assert again["name"] == "RetailSur Group"
        assert again["description"] == "User-edited description"
        slugs = {item["slug"] for item in client.get("/api/v1/workspaces").json()["workspaces"]}
        assert slugs == {RETAILSUR_SLUG, HORIZON_SLUG}


def test_create_retrieve_update_and_duplicate_slug():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            json={
                "name": "Northwind Labs",
                "slug": "northwind-labs",
                "industry": "technology",
                "template": "general",
                "description": "User-created workspace",
            },
        )
        assert created.status_code == 201
        workspace = created.json()
        fetched = client.get(f"/api/v1/workspaces/{workspace['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["slug"] == "northwind-labs"
        duplicate = client.post(
            "/api/v1/workspaces",
            json={"name": "Copy", "slug": "northwind-labs", "industry": "technology"},
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["detail"]["code"] == "duplicate_slug"
        updated = client.patch(
            f"/api/v1/workspaces/{workspace['id']}",
            json={"name": "Northwind Research"},
        )
        assert updated.json()["name"] == "Northwind Research"


def test_archive_restore_and_preference_rules():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            json={"name": "Temp Co", "slug": "temp-co", "industry": "general", "template": "blank"},
        ).json()
        workspace_id = created["id"]
        prefer = client.patch("/api/v1/preferences", json={"preferred_workspace_id": workspace_id})
        assert prefer.status_code == 200
        assert prefer.json()["preferred_workspace_slug"] == "temp-co"
        archived = client.post(f"/api/v1/workspaces/{workspace_id}/archive")
        assert archived.status_code == 200
        assert archived.json()["status"] == "archived"
        listed = client.get("/api/v1/workspaces").json()["workspaces"]
        assert "temp-co" not in {item["slug"] for item in listed}
        management = client.get("/api/v1/workspaces?include_archived=true").json()["workspaces"]
        assert "temp-co" in {item["slug"] for item in management}
        prefer_archived = client.patch("/api/v1/preferences", json={"preferred_workspace_id": workspace_id})
        assert prefer_archived.status_code == 409
        prefs = client.get("/api/v1/preferences").json()
        assert prefs["preferred_workspace_id"] is None
        mutate = client.patch(f"/api/v1/workspaces/{workspace_id}", json={"name": "Nope"})
        assert mutate.status_code == 409
        restored = client.post(f"/api/v1/workspaces/{workspace_id}/restore")
        assert restored.json()["status"] == "active"
        assert restored.json()["name"] == "Temp Co"


def test_configuration_validation_and_module_registry():
    with TestClient(app) as client:
        catalog = client.get("/api/v1/modules")
        assert catalog.status_code == 200
        ids = {item["id"] for item in catalog.json()["modules"]}
        assert {"overview", "settings", "intelligence", "data.hub", "agent"} <= ids
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        assert "commerce" not in horizon["configuration"]["enabled_modules"]
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        assert "commerce" in retail["configuration"]["enabled_modules"]
        invalid = client.patch(
            f"/api/v1/workspaces/{horizon['id']}/configuration",
            json={"enabled_modules": ["overview", "not-a-module"]},
        )
        assert invalid.status_code == 422
        patched = client.patch(
            f"/api/v1/workspaces/{horizon['id']}/configuration",
            json={"enabled_modules": ["overview", "customers", "settings"]},
        )
        assert patched.status_code == 200
        enabled = {item["id"] for item in patched.json()["modules"] if item["enabled"]}
        assert enabled == {"overview", "customers", "investigations", "automations", "approvals", "settings"}


def test_unknown_workspace_does_not_substitute_another():
    with TestClient(app) as client:
        missing = client.get("/api/v1/workspaces/00000000-0000-4000-8000-000000000099")
        assert missing.status_code == 404
        assert missing.json()["detail"]["code"] == "workspace_not_found"
        missing_slug = client.get("/api/v1/workspaces/slug/does-not-exist")
        assert missing_slug.status_code == 404
        retail = client.get("/api/v1/workspaces/slug/retailsur")
        assert retail.status_code == 200
        assert retail.json()["slug"] == "retailsur"


def test_persistence_survives_application_restart(tmp_path, monkeypatch):
    db = tmp_path / "restart.sqlite"
    monkeypatch.setenv("CORTEX_DATABASE_URL", f"sqlite:///{db}")
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            json={"name": "Durable Co", "slug": "durable-co", "industry": "general"},
        ).json()
        workspace_id = created["id"]
    with TestClient(app) as client:
        fetched = client.get(f"/api/v1/workspaces/{workspace_id}")
        assert fetched.status_code == 200
        assert fetched.json()["slug"] == "durable-co"


def test_openapi_includes_workspace_routes():
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert "/api/v1/workspaces" in paths
        assert "/api/v1/preferences" in paths
        assert "/api/v1/modules" in paths
        assert "/api/v1/investigations/nyc311" in paths
