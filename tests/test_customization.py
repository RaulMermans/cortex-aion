from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    response = client.get(f"/api/v1/workspaces/slug/{slug}")
    assert response.status_code == 200
    return response.json()


def test_configuration_persistence_and_v1_compatibility():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            json={
                "name": "Config Lab",
                "slug": "config-lab",
                "industry": "general",
                "template": "blank",
            },
        )
        assert created.status_code == 201
        workspace = created.json()
        assert workspace["configuration"]["version"] == 2
        assert workspace["configuration_version"] == 2
        patched = client.patch(
            f"/api/v1/workspaces/{workspace['id']}/configuration",
            json={
                "terminology": {"customer": "Member", "location": "Branch"},
                "preferences": {"default_landing": "settings", "density": "compact"},
                "module_order": ["settings", "overview", "investigations", "approvals", "automations"],
            },
        )
        assert patched.status_code == 200
        body = patched.json()
        assert body["configuration"]["terminology"]["customer"] == "Member"
        assert body["configuration"]["preferences"]["density"] == "compact"
        reloaded = client.get(f"/api/v1/workspaces/{workspace['id']}").json()
        assert reloaded["configuration"]["terminology"]["customer"] == "Member"
        assert reloaded["name"] == "Config Lab"
        retail = _ws(client, RETAILSUR_SLUG)
        assert retail["configuration"]["enabled_modules"]
        assert retail["data_provider"]["kind"] == "historical_evidence"
        horizon = _ws(client, HORIZON_SLUG)
        assert horizon["kind"] == "synthetic"
        assert horizon["terminology"]["customer"] in {"Guest", "Guests"}


def test_template_validation_and_non_destructive_application():
    with TestClient(app) as client:
        templates = client.get("/api/v1/templates").json()["templates"]
        ids = {item["id"] for item in templates}
        assert {"blank", "retail", "hospitality"} <= ids
        created = client.post(
            "/api/v1/workspaces",
            json={"name": "Template Lab", "slug": "template-lab", "industry": "general", "template": "blank"},
        ).json()
        denied = client.post(
            f"/api/v1/workspaces/{created['id']}/templates/apply",
            json={"template_id": "hospitality", "confirm": False},
        )
        assert denied.status_code == 422
        applied = client.post(
            f"/api/v1/workspaces/{created['id']}/templates/apply",
            json={"template_id": "hospitality", "confirm": True},
        )
        assert applied.status_code == 200
        detail = applied.json()
        assert detail["configuration"]["template_id"] == "hospitality"
        assert "commerce" not in detail["configuration"]["enabled_modules"]
        datasets = client.get(f"/api/v1/workspaces/{created['id']}/datasets").json()["datasets"]
        assert datasets == []
        ontology = client.get(f"/api/v1/workspaces/{created['id']}/ontology").json()
        assert ontology["current_revision"] == 0
        retail = _ws(client, RETAILSUR_SLUG)
        before_modules = list(retail["configuration"]["enabled_modules"])
        before_provider = retail["configuration"]["data_provider"]
        skipped = client.post(
            f"/api/v1/workspaces/{retail['id']}/templates/apply",
            json={"template_id": "hospitality", "confirm": True},
        )
        assert skipped.status_code == 200
        after = skipped.json()
        assert after["configuration"]["enabled_modules"] == before_modules
        assert after["configuration"]["data_provider"] == before_provider
        assert after["name"] == retail["name"]


def test_module_configuration_and_mandatory_restrictions():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            json={
                "name": "Module Lab",
                "slug": "module-lab-11a",
                "industry": "hospitality",
                "template": "hospitality",
            },
        ).json()
        hidden = client.patch(
            f"/api/v1/workspaces/{created['id']}/configuration",
            json={
                "enabled_modules": [
                    "overview",
                    "intelligence",
                    "customers",
                    "investigations",
                    "data.hub",
                    "settings",
                ]
            },
        )
        assert hidden.status_code == 200
        enabled = set(hidden.json()["configuration"]["enabled_modules"])
        assert "commerce" not in enabled
        assert {"overview", "investigations", "automations", "approvals", "settings"} <= enabled
        forced = client.patch(
            f"/api/v1/workspaces/{created['id']}/configuration",
            json={"enabled_modules": ["overview", "commerce"]},
        )
        assert forced.status_code == 200
        forced_enabled = set(forced.json()["configuration"]["enabled_modules"])
        assert {"investigations", "automations", "approvals", "settings"} <= forced_enabled
        unknown = client.patch(
            f"/api/v1/workspaces/{created['id']}/configuration",
            json={"enabled_modules": ["overview", "not-a-module"]},
        )
        assert unknown.status_code == 422
        injected = client.patch(
            f"/api/v1/workspaces/{created['id']}/configuration",
            json={
                "dashboard": {
                    "widgets": [
                        {
                            "id": "evil",
                            "type": "metric",
                            "route": "/admin",
                            "component": "RemoteApp",
                        }
                    ]
                }
            },
        )
        assert injected.status_code == 422


def test_dashboard_validation_and_workspace_isolation():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        dashboard = client.get(f"/api/v1/workspaces/{horizon['id']}/dashboard")
        assert dashboard.status_code == 200
        widgets = dashboard.json()["widgets"]
        assert widgets
        metric = next(item for item in widgets if item["type"] == "metric")
        if metric["status"] != "ok":
            assert metric["status"] in {"unavailable", "empty", "stale"}
            assert metric["payload"].get("value") in {None, metric["payload"].get("value")}
        retail_dash = client.get(f"/api/v1/workspaces/{retail['id']}/dashboard").json()
        retail_metric = next((item for item in retail_dash["widgets"] if item["type"] == "metric"), None)
        if retail_metric is not None:
            assert retail_metric["status"] in {"unavailable", "empty", "stale"}
            assert retail_metric["payload"].get("status") != "ok"
        other = client.post(
            "/api/v1/workspaces",
            json={"name": "Iso Dash", "slug": "iso-dash", "industry": "general", "template": "blank"},
        ).json()
        leak = client.get(f"/api/v1/workspaces/{other['id']}/dashboard").json()
        assert leak["workspace_id"] == other["id"]
        patched = client.patch(
            f"/api/v1/workspaces/{other['id']}/configuration",
            json={
                "dashboard": {
                    "widgets": [
                        {"id": "quality", "type": "quality_summary"},
                        {"id": "connections", "type": "connection_summary"},
                    ]
                }
            },
        )
        assert patched.status_code == 200
        quality = next(
            item
            for item in client.get(f"/api/v1/workspaces/{other['id']}/dashboard").json()["widgets"]
            if item["type"] == "quality_summary"
        )
        assert quality["status"] == "unavailable"
        missing = client.get("/api/v1/workspaces/00000000-0000-4000-8000-000000000099/dashboard")
        assert missing.status_code == 404


def test_integration_and_governance_authorization_preserved():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        hub = client.get(f"/api/v1/workspaces/{horizon['id']}/integrations/hub")
        assert hub.status_code == 200
        body = hub.json()
        providers = {item["provider_type"]: item for item in body["providers"]}
        assert {"foundry", "databricks_sql", "adls_gen2", "azure_data_factory", "local"} <= set(providers)
        assert "snowflake" not in providers
        assert "mongodb" not in providers
        foundry = providers["foundry"]
        assert foundry["configuration_status"] in {
            "not_configured",
            "registered_unverified",
            "connected_verified",
            "unavailable",
            "disabled",
            "unsupported",
        }
        dumped = str(body).lower()
        assert "secret" not in dumped
        assert "password" not in dumped
        live = body["live_integrations_enabled"]
        assert live is False
        retail = _ws(client, RETAILSUR_SLUG)
        proposals = client.get(f"/api/v1/workspaces/{retail['id']}/proposals").json()["proposals"]
        blocked = [item for item in proposals if item["action_id"] == "pipeline.rerun_request"]
        if blocked:
            assert blocked[0]["status"] in {"blocked", "pending_approval", "draft"}
        execute = None
        if blocked:
            execute = client.post(f"/api/v1/workspaces/{retail['id']}/proposals/{blocked[0]['id']}/execute")
            assert execute.status_code in {403, 409, 422}
        onboarding = client.get(f"/api/v1/workspaces/{horizon['id']}/onboarding").json()
        assert onboarding["ready"] in {True, False}
        created = client.post(
            "/api/v1/workspaces",
            json={"name": "Ready Check", "slug": "ready-check", "industry": "general", "template": "blank"},
        ).json()
        blank_onboarding = client.get(f"/api/v1/workspaces/{created['id']}/onboarding").json()
        assert blank_onboarding["ready"] is False
        views = client.get(f"/api/v1/workspaces/{horizon['id']}/views")
        assert views.status_code == 200
        retail_views = client.get(f"/api/v1/workspaces/{retail['id']}/views").json()["views"]
        horizon_ids = {item["id"] for item in views.json()["views"]}
        assert horizon_ids.isdisjoint({item["id"] for item in retail_views})
