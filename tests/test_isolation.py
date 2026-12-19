from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import IdentityRecord, MembershipRecord
from app.db.session import session_scope
from app.main import app


def test_workspace_configurations_are_isolated():
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        client.patch(
            f"/api/v1/workspaces/{retail['id']}/configuration",
            json={"enabled_modules": ["overview", "commerce", "settings"]},
        )
        client.patch(
            f"/api/v1/workspaces/{horizon['id']}/configuration",
            json={"enabled_modules": ["overview", "customers", "settings"]},
        )
        retail_after = client.get(f"/api/v1/workspaces/{retail['id']}").json()
        horizon_after = client.get(f"/api/v1/workspaces/{horizon['id']}").json()
        mandatory = {"overview", "investigations", "automations", "approvals", "settings"}
        assert set(retail_after["configuration"]["enabled_modules"]) == mandatory | {"commerce"}
        assert set(horizon_after["configuration"]["enabled_modules"]) == mandatory | {"customers"}
        assert retail_after["data_provider"]["kind"] == "historical_evidence"
        assert horizon_after["data_provider"]["kind"] == "not_configured"


def test_provider_readiness_is_workspace_scoped():
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        assert retail["data_provider"]["kind"] != horizon["data_provider"]["kind"]
        caps_retail = client.get(f"/api/v1/workspaces/{retail['id']}/capabilities").json()
        caps_horizon = client.get(f"/api/v1/workspaces/{horizon['id']}/capabilities").json()
        assert caps_retail["workspace_id"] == retail["id"]
        assert caps_horizon["workspace_id"] == horizon["id"]
        retail_data = next(item for item in caps_retail["capabilities"] if item["id"] == "workspace.data")
        horizon_data = next(item for item in caps_horizon["capabilities"] if item["id"] == "workspace.data")
        assert retail_data["state"] == "historical"
        assert horizon_data["state"] == "unavailable"
        agent = next(item for item in caps_retail["capabilities"] if item["id"] == "workspace.agent")
        assert agent["state"] == "unavailable"


def test_unauthorized_identity_cannot_modify_workspace(monkeypatch):
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        workspace_id = retail["id"]
        original_name = retail["name"]
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "intruder-identity")
        forbidden = client.patch(f"/api/v1/workspaces/{workspace_id}", json={"name": "Hijacked"})
        assert forbidden.status_code == 403
        listed = client.get("/api/v1/workspaces").json()["workspaces"]
        assert listed == []
        archive = client.post(f"/api/v1/workspaces/{workspace_id}/archive")
        assert archive.status_code == 403
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "dev-local-owner")
        still = client.get("/api/v1/workspaces/slug/retailsur").json()
        assert still["name"] == original_name


def test_viewer_role_enforced(monkeypatch):
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-local") is None:
                session.add(IdentityRecord(id="viewer-local", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-local"))
            if existing is None:
                session.add(
                    MembershipRecord(workspace_id=retail["id"], identity_id="viewer-local", role="viewer")
                )
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-local")
        readable = client.get(f"/api/v1/workspaces/{retail['id']}")
        assert readable.status_code == 200
        denied = client.patch(f"/api/v1/workspaces/{retail['id']}", json={"name": "Nope"})
        assert denied.status_code == 403
        denied_cfg = client.patch(
            f"/api/v1/workspaces/{retail['id']}/configuration",
            json={"enabled_modules": ["overview", "settings"]},
        )
        assert denied_cfg.status_code == 403
        denied_archive = client.post(f"/api/v1/workspaces/{retail['id']}/archive")
        assert denied_archive.status_code == 403


def test_live_provider_failure_never_falls_back_to_demo(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "azure")
    monkeypatch.setenv("CORTEX_STORAGE_ACCOUNT", "stinvalidname")
    monkeypatch.setenv("CORTEX_SILVER_PATH", "nyc311/silver.parquet")
    monkeypatch.setenv("CORTEX_QUARANTINE_PATH", "nyc311/quarantine.parquet")

    def fail():
        raise RuntimeError("private credential")

    monkeypatch.setattr("app.providers.data.load_batch", fail)
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur")
        assert retail.status_code == 200
        assert retail.json()["data_provider"]["kind"] == "historical_evidence"
        response = client.get("/api/v1/investigations/nyc311")
        assert response.status_code == 503
        assert "synthetic" not in response.text.lower()
        assert response.json().get("provenance") is None
