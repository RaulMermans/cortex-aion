from fastapi.testclient import TestClient

from app.main import app
from app.source import demo_batch


def test_health():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["service"] == "cortex-aion-api"
        assert "version" in body


def test_system_status_demo(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "demo")
    with TestClient(app) as client:
        response = client.get("/api/v1/system/status")
        assert response.status_code == 200
        body = response.json()
        assert body["mode"] == "demo"
        assert body["data_provider"]["id"] == "demo"
        assert body["data_provider"]["available"] is True
        assert body["agent_provider"]["available"] is False
        assert body["agent_provider"]["reason"] == "not_configured"
        assert body["azure_configured"] is False


def test_capabilities_demo_labels(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "demo")
    with TestClient(app) as client:
        response = client.get("/api/v1/capabilities")
        assert response.status_code == 200
        by_id = {c["id"]: c for c in response.json()["capabilities"]}
        assert by_id["investigation.nyc311"]["provenance"] == "synthetic_demo"
        assert by_id["investigation.nyc311"]["state"] == "demo"
        assert by_id["agent.aion"]["state"] == "unavailable"
        assert by_id["workspace.retailsur"]["state"] == "historical"


def test_workspaces_exclude_nyc311_and_persist(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "demo")
    with TestClient(app) as client:
        response = client.get("/api/v1/workspaces")
        assert response.status_code == 200
        body = response.json()
        assert body["persistence"] == "sqlite"
        slugs = {w["slug"] for w in body["workspaces"]}
        assert slugs == {"retailsur", "horizon-hospitality"}
        assert "nyc311" not in slugs


def test_v1_investigation_matches_legacy(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "demo")
    with TestClient(app) as client:
        legacy = client.get("/api/investigation")
        v1 = client.get("/api/v1/investigations/nyc311")
        assert legacy.status_code == 200
        assert v1.status_code == 200
        assert legacy.json() == v1.json()
        assert v1.json()["provenance"]["mode"] == "demo"


def test_invalid_mode_on_status(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "prod")
    with TestClient(app) as client:
        response = client.get("/api/v1/system/status")
        assert response.status_code == 500
        assert "demo or azure" in response.json()["detail"]


def test_azure_mode_failure_never_returns_demo(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "azure")
    monkeypatch.setenv("CORTEX_STORAGE_ACCOUNT", "stinvalidname")
    monkeypatch.setenv("CORTEX_SILVER_PATH", "nyc311/silver.parquet")
    monkeypatch.setenv("CORTEX_QUARANTINE_PATH", "nyc311/quarantine.parquet")

    def fail():
        raise RuntimeError("private credential")

    monkeypatch.setattr("app.providers.data.load_batch", fail)
    with TestClient(app) as client:
        for path in ("/api/investigation", "/api/v1/investigations/nyc311"):
            response = client.get(path)
            assert response.status_code == 503
            text = response.text
            assert "private credential" not in text
            assert "synthetic" not in text.lower()
            if response.headers.get("content-type", "").startswith("application/json"):
                assert response.json().get("provenance") is None


def test_azure_status_not_configured(monkeypatch):
    monkeypatch.setenv("CORTEX_MODE", "azure")
    monkeypatch.delenv("CORTEX_STORAGE_ACCOUNT", raising=False)
    monkeypatch.delenv("CORTEX_SILVER_PATH", raising=False)
    monkeypatch.delenv("CORTEX_QUARANTINE_PATH", raising=False)
    with TestClient(app) as client:
        body = client.get("/api/v1/system/status").json()
        assert body["mode"] == "azure"
        assert body["azure_configured"] is False
        assert body["data_provider"]["available"] is False
        cap = {c["id"]: c for c in client.get("/api/v1/capabilities").json()["capabilities"]}
        assert cap["investigation.nyc311"]["provenance"] == "live_azure"


def test_agent_send_not_configured():
    from app.providers.agent import AgentNotConfigured, UnavailableFoundryProvider
    from app.schemas import AgentMessage

    provider = UnavailableFoundryProvider()
    assert provider.availability().available is False
    try:
        provider.send(AgentMessage(content="hello"))
        raise AssertionError("send must fail")
    except AgentNotConfigured:
        pass


def test_demo_batch_keys_are_synthetic():
    silver, quarantine, provenance = demo_batch()
    assert provenance["mode"] == "demo"
    keys = [r["unique_key"] for r in silver + quarantine]
    assert all(k.startswith("DEMO-") for k in keys)


def test_openapi_includes_v1():
    with TestClient(app) as client:
        spec = client.get("/openapi.json").json()
        paths = spec["paths"]
        assert "/api/v1/health" in paths
        assert "/api/v1/system/status" in paths
        assert "/api/v1/capabilities" in paths
        assert "/api/v1/investigations/nyc311" in paths
        assert "/api/investigation" in paths
