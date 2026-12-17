from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def _horizon_catalog(client: TestClient) -> tuple[dict, dict]:
    workspace = _ws(client, HORIZON_SLUG)
    connections = client.get(f"/api/v1/workspaces/{workspace['id']}/connections").json()["connections"]
    catalog = next(item for item in connections if item["provider_type"] == "synthetic" and "catalog" in item["name"].lower())
    return workspace, catalog


def test_connection_lifecycle_authorization_and_disable():
    with TestClient(app) as client:
        workspace, catalog = _horizon_catalog(client)
        assert catalog["status"] == "unverified"
        created = client.post(
            f"/api/v1/workspaces/{workspace['id']}/connections",
            json={
                "name": "Second synthetic catalog",
                "binding_id": "binding.synthetic.catalog",
                "authorized_resources": ["horizon_demo.hospitality"],
                "capabilities": ["discover", "inspect", "verify"],
            },
        )
        assert created.status_code == 201
        body = created.json()
        assert body["status"] == "unverified"
        verified = client.post(f"/api/v1/workspaces/{workspace['id']}/connections/{body['id']}/verify")
        assert verified.status_code == 200
        assert verified.json()["status"] == "operational"
        assert verified.json()["last_verified_at"]
        disabled = client.patch(
            f"/api/v1/workspaces/{workspace['id']}/connections/{body['id']}",
            json={"enabled": False},
        )
        assert disabled.json()["status"] == "disabled"
        blocked = client.get(f"/api/v1/workspaces/{workspace['id']}/connections/{body['id']}/assets")
        assert blocked.status_code == 409
        audit = client.get(f"/api/v1/workspaces/{workspace['id']}/connections/{body['id']}/audit").json()["events"]
        assert {item["category"] for item in audit} >= {"configuration", "verify", "disable"}
        still = client.get(f"/api/v1/workspaces/{workspace['id']}/connections/{body['id']}")
        assert still.status_code == 200
        retail = _ws(client, RETAILSUR_SLUG)
        isolated = client.get(f"/api/v1/workspaces/{retail['id']}/connections/{body['id']}")
        assert isolated.status_code == 404


def test_authorized_discovery_register_and_isolation():
    with TestClient(app) as client:
        workspace, catalog = _horizon_catalog(client)
        client.post(f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/verify")
        assets = client.get(f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/assets").json()["assets"]
        assert all(item["authorized"] for item in assets)
        assert not any("payroll" in item["qualified_name"] for item in assets)
        bookings = next(item for item in assets if item["id"] == "horizon_demo.hospitality.bookings")
        inspected = client.get(
            f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/assets/{bookings['id']}"
        )
        assert inspected.status_code == 200
        assert inspected.json()["provenance"] == "synthetic_demo"
        denied = client.get(
            f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/assets/finance.payroll.employees"
        )
        assert denied.status_code == 403
        registered = client.post(
            f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/assets/{bookings['id']}/register",
            json={"asset_id": bookings["id"], "slug": "synthetic-bookings-09c", "data_policy_acknowledged": True},
        )
        assert registered.status_code == 201
        dataset = registered.json()
        assert dataset["provenance_kind"] == "synthetic_demo"
        assert dataset["availability"] == "available"
        version = client.get(
            f"/api/v1/workspaces/{workspace['id']}/datasets/{dataset['id']}"
        ).json()["current_version"]
        assert version["provenance"]["details"]["connection_id"] == catalog["id"]
        retail = _ws(client, RETAILSUR_SLUG)
        cross = client.get(
            f"/api/v1/workspaces/{retail['id']}/connections/{catalog['id']}/assets/{bookings['id']}"
        )
        assert cross.status_code == 404


def test_semantic_query_adapter_and_local_horizon_metrics():
    with TestClient(app) as client:
        workspace, catalog = _horizon_catalog(client)
        client.post(f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/verify")
        from app.config import load_settings
        from app.db.session import session_scope
        from app.datasets.service import DatasetService
        from app.integrations.schemas import SemanticQuerySpec
        from app.integrations.service import IntegrationService
        from app.security.local_identity import resolve_local_identity
        from app.workspaces.service import WorkspaceService

        with session_scope() as session:
            settings = load_settings()
            identity = resolve_local_identity(settings)
            workspaces = WorkspaceService(session, identity)
            datasets = DatasetService(session, workspaces, settings)
            integrations = IntegrationService(session, workspaces, datasets, settings)
            result = integrations.query_asset(
                workspace["id"],
                catalog["id"],
                "horizon_demo.hospitality.bookings",
                SemanticQuerySpec(aggregation="count"),
            )
            assert result["value"] == 4
            assert result["provenance"] == "synthetic_demo"
        metrics = client.get(f"/api/v1/workspaces/{workspace['id']}/intelligence/metrics").json()["metrics"]
        bookings = next(item for item in metrics if item["slug"] == "total-booking-records")
        queried = client.post(
            f"/api/v1/workspaces/{workspace['id']}/intelligence/query",
            json={"metric_id": bookings["id"]},
        )
        assert queried.status_code == 200
        assert queried.json()["status"] in {"ok", "empty"}
        if queried.json()["status"] == "ok":
            assert queried.json()["value"] is not None


def test_unavailable_provider_has_no_synthetic_fallback():
    with TestClient(app) as client:
        workspace = _ws(client, HORIZON_SLUG)
        created = client.post(
            f"/api/v1/workspaces/{workspace['id']}/connections",
            json={
                "name": "Unavailable fixture",
                "binding_id": "binding.synthetic.unavailable",
                "authorized_resources": ["horizon_demo"],
                "capabilities": ["verify", "discover"],
            },
        )
        connection_id = created.json()["id"]
        verified = client.post(f"/api/v1/workspaces/{workspace['id']}/connections/{connection_id}/verify")
        assert verified.json()["status"] == "unavailable"
        assert verified.json()["last_failure"]
        assets = client.get(f"/api/v1/workspaces/{workspace['id']}/connections/{connection_id}/assets")
        assert assets.status_code in {503, 409, 422, 403}


def test_data_factory_observations_are_labelled_synthetic():
    with TestClient(app) as client:
        workspace, catalog = _horizon_catalog(client)
        client.post(f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/verify")
        payload = client.get(f"/api/v1/workspaces/{workspace['id']}/connections/{catalog['id']}/operations").json()
        assert payload["runs"]
        assert payload["labelled"] == "synthetic"
        assert payload["runs"][0]["run_id"]
        providers = client.get(f"/api/v1/workspaces/{workspace['id']}/operations/providers").json()["providers"]
        assert any(item["id"].startswith("connection.") for item in providers)


def test_safe_sql_and_sprint_09b_toolset_regression(monkeypatch):
    from app.integrations.sql import semantic_select
    from app.providers.foundry import FoundryAgentProvider
    from tests.test_foundry_provider import _client, settings
    from types import SimpleNamespace
    from unittest.mock import Mock
    from app.providers.agent import AgentTurnRequest

    sql, params = semantic_select(
        catalog="main",
        schema="gold",
        table="sales",
        aggregation="sum",
        measure="amount",
        filters=[("region", "eq", "ES")],
        group_by=["region"],
        date_column=None,
        date_from=None,
        date_to=None,
        max_rows=20,
    )
    assert "DROP" not in sql.upper()
    assert "?" in sql
    assert params == ["ES"]
    try:
        semantic_select(
            catalog="main;drop",
            schema="gold",
            table="sales",
            aggregation="sum",
            measure="amount",
            filters=[],
            group_by=[],
            date_column=None,
            date_from=None,
            date_to=None,
            max_rows=10,
        )
        raise AssertionError("invalid identifier accepted")
    except ValueError:
        pass

    provider = FoundryAgentProvider(settings(foundry_tools_enabled=True, foundry_inline_tools=True))
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    item = SimpleNamespace(type="function_call", name="search_entities", call_id="c1", arguments='{"query":"x"}')
    done = SimpleNamespace(status="completed", output=[], output_text="Denied.", id="resp_2")
    client.responses.create.side_effect = [
        SimpleNamespace(status="incomplete", output=[item], output_text="", id="resp_1"),
        done,
    ]
    _client(provider, monkeypatch, client)
    executed = []
    result = provider.execute_turn(
        AgentTurnRequest(conversation_id="local", user_message="Search"),
        execute_tool=lambda name, arguments: executed.append(name) or {"status": "ok"},
    )
    assert executed == []
    assert "tool_not_in_active_toolset" in result.events[0].get("metadata", {}).get("error_code", "") or any(
        event.get("event_type") == "tool_authorization_denied" for event in result.events
    )
    encoded = provider._bounded_context({"untrusted": {"blob": "x" * 20_000}, "semantic": {"relevant_metric_definitions": ["m"] * 400}})
    assert len(encoded.encode("utf-8")) <= 8192
