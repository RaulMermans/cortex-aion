"""The public demonstration: what it refuses, that visitors are separate, and that private settings stop it."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient
import pytest

from app import public_demo
from app.config import PUBLIC_DEMO_FORBIDDEN, load_settings
from app.main import app
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID

W = f"/api/v1/workspaces/{HORIZON_ID}"


@pytest.fixture
def demo(monkeypatch):
    for name in (*PUBLIC_DEMO_FORBIDDEN, "CORTEX_AGENT_HARNESS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CORTEX_PUBLIC_DEMO", "1")
    monkeypatch.setenv("CORTEX_ENV", "container")
    monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "private-owner")
    with TestClient(app, base_url="https://demo.test") as client:
        yield client


def test_public_and_private_configuration_cannot_be_mixed(monkeypatch):
    monkeypatch.setenv("CORTEX_PUBLIC_DEMO", "1")
    # The fixture for the private application sets a database address.
    with pytest.raises(ValueError, match="CORTEX_DATABASE_URL"):
        load_settings()
    monkeypatch.delenv("CORTEX_DATABASE_URL")
    root = load_settings().data_storage_path.parent
    assert "cortex-public-demo" in root.name and str(root) in load_settings().database_url
    for name, value in (
        ("CORTEX_MODE", "azure"),
        ("CORTEX_FOUNDRY_ENABLED", "1"),
        ("CORTEX_LIVE_INTEGRATIONS", "1"),
        ("CORTEX_RETAILSUR_LIVE_ENABLED", "1"),
        ("CORTEX_AGENT_HARNESS", "1"),
        ("FOUNDRY_PROJECT_ENDPOINT", "https://secret-name.services.ai.azure.com/api/projects/x"),
        ("CORTEX_DATABRICKS_HOST", "secret-name.azuredatabricks.net"),
        ("IDENTITY_ENDPOINT", "http://secret-name/msi"),
    ):
        with monkeypatch.context() as patch:
            patch.setenv(name, value)
            with pytest.raises(ValueError, match=name) as refused:
                load_settings()
            assert "secret-name" not in str(refused.value)
    monkeypatch.setenv("CORTEX_PUBLIC_DEMO", "yes please")
    with pytest.raises(ValueError, match="CORTEX_PUBLIC_DEMO"):
        load_settings()


def test_everything_not_listed_is_refused(demo):
    routes = {(method.upper(), path) for path, item in app.openapi()["paths"].items() for method in item}
    listed = {("GET", path) for path in public_demo.READS} | {("POST", path) for path in public_demo.CALCULATIONS} | set(public_demo.CHANGES)
    assert listed - routes == {("GET", "/api/v1/demo")}, "the list names a route that does not exist"
    sensitive = r"/(datasets|sources|connections|integrations|operations|configuration|templates|archive|restore|publish|conversations|turns|tools|live-gold)\b|/governance/audit|nyc311|/api/investigation|/bindings"
    assert not [path for _, path in listed if re.search(sensitive, path)]
    for method, path in routes - listed:
        concrete = re.sub(r"\{\w+\}", "x", path.replace("{workspace_id}", HORIZON_ID))
        reply = demo.request(method, concrete)
        assert reply.status_code == 403 and reply.json()["detail"]["code"] == "not_in_public_demo", (method, path)
    for path in ("/", "/legacy", "/docs", "/openapi.json", "/redoc", "/static/favicon.ico", "/api/investigation", f"{W}/", f"/api/v1/../v1/workspaces/{RETAILSUR_ID}",
                 f"/api/v1/workspaces/{RETAILSUR_ID}", f"/api/v1/workspaces/{RETAILSUR_ID}/dashboard", f"{W}%2Fdatasets", f"{W}/entities/x%2F..%2F..%2Fdatasets"):
        assert demo.get(path).status_code == 403, path
    assert demo.request("OPTIONS", W).status_code == 403
    assert demo.get("/api/v1/workspaces/slug/retailsur").status_code == 404


def test_visitors_are_separate_bounded_and_can_start_over(demo, monkeypatch):
    other = TestClient(app, base_url="https://demo.test")
    pristine = demo.get(f"{W}/investigations").json()["investigations"]
    for reading in (demo.get(f"{W}/dashboard"), demo.get(f"{W}/entities")):
        assert reading.status_code == 200 and reading.headers["x-cortex-profile"] == "public-demo"
    assert not demo.cookies, "reading must not start a session"
    assert [item["slug"] for item in demo.get("/api/v1/workspaces?include_archived=true").json()["workspaces"]] == ["horizon-hospitality"]
    assert "private-owner" not in demo.get("/api/v1/bootstrap").text

    created = demo.post(f"{W}/investigations", json={"title": "Only mine"})
    assert created.status_code == 201
    # Unchanged readers share one stored answer; a visitor with changes never receives it.
    assert len(demo.get(f"{W}/investigations").json()["investigations"]) == len(pristine) + 1
    for _ in range(2):
        assert other.get(f"{W}/investigations").json()["investigations"] == pristine
    revenue, sold = other.get(f"{W}/intelligence/metrics").json()["metrics"][:2]
    answers = [other.post(f"{W}/intelligence/query", json={"metric_id": item["id"]}).json() for item in (revenue, sold, revenue)]
    assert answers[0] == answers[2] != answers[1]
    cookie = created.headers["set-cookie"]
    assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=Strict"))
    case = created.json()["id"]
    assert demo.get(f"{W}/investigations/{case}").status_code == 200
    assert other.get(f"{W}/investigations/{case}").status_code == 404
    pending = next(item for item in demo.get(f"{W}/proposals").json()["proposals"] if item["status"] == "pending_approval")
    detail = demo.get(f"{W}/proposals/{pending['id']}").json()
    decision = {"rationale": "Checked.", "revision": detail["revision"], "payload_hash": detail["payload_hash"]}
    assert demo.post(f"{W}/proposals/{pending['id']}/approve", json=decision).json()["status"] == "approved"
    assert other.get(f"{W}/proposals/{pending['id']}").json()["status"] == "pending_approval"
    # A made-up or foreign cookie value opens nothing.
    other.cookies.set("cortex_demo", "A" * 32, domain="demo.test")
    assert len(other.get(f"{W}/investigations").json()["investigations"]) == len(pristine)

    assert demo.post(f"{W}/investigations", content=b"{" + b" " * public_demo.MAX_BODY).status_code == 413
    monkeypatch.setattr(public_demo, "MAX_CHANGES", 2)
    assert demo.post(f"{W}/investigations", json={"title": "One too many"}).status_code == 429
    monkeypatch.setattr(public_demo, "MAX_VISITORS_PER_ADDRESS", 1)
    crowd = {"x-cortex-client": "198.51.100.7"}
    codes = [TestClient(app, base_url="https://demo.test").post(f"{W}/investigations", json={"title": "Crowd"}, headers=crowd).status_code for _ in range(2)]
    assert codes == [201, 503], "one address cannot take every place"
    public_demo.visitors.forget(next(key for key, item in public_demo.visitors._known.items() if item.client))
    monkeypatch.setattr(public_demo, "MAX_VISITORS", 1)
    full = other.post(f"{W}/investigations", json={"title": "No room"})
    assert full.status_code == 503 and other.get(f"{W}/investigations").status_code == 200
    root = load_settings().data_storage_path.parent
    assert len(list(root.glob("visitor-*"))) == 1

    assert demo.post("/api/v1/demo/reset", json={}).status_code == 200
    assert demo.get(f"{W}/investigations").json()["investigations"] == pristine
    assert not list(root.glob("visitor-*"))
    monkeypatch.setattr(public_demo, "REQUESTS_PER_MINUTE", 1)
    assert demo.get(W).status_code == 429 and demo.get("/api/v1/health").status_code == 200
