"""End-to-end journeys over simulated providers. These never contact Azure and are not live acceptance."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pyarrow as pa
import pytest
from deltalake import DeltaTable, write_deltalake
from fastapi.testclient import TestClient

from app.integrations.adapters import azure
from app.intelligence import live_gold
from app.main import app
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID

RETAIL = f"/api/v1/workspaces/{RETAILSUR_ID}"
HORIZON = f"/api/v1/workspaces/{HORIZON_ID}"
RESULT_FIELDS = {
    "metric_id", "metric_name", "description", "ontology_revision_id", "value", "series", "unit", "currency", "applied_filters",
    "computed_at", "status", "execution_mode", "truncated", "warnings", "evidence_reference", "provenance",
}


def ok(response, status: int = 200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def tool(client: TestClient, base: str, name: str, **arguments) -> dict:
    return ok(client.post(f"{base}/agent/tools/execute", json={"tool_name": name, "arguments": arguments}))


def metric(client: TestClient, base: str, slug: str) -> dict:
    return next(item for item in ok(client.get(f"{base}/intelligence/metrics"))["metrics"] if item["slug"] == slug)


def query(client: TestClient, base: str, item: dict, **extra) -> dict:
    return ok(client.post(f"{base}/intelligence/query", json={"metric_id": item["id"], **extra}))


def gold_rows(*rows: tuple[date, int, str, str, str, int]) -> pa.Table:
    days, stores, categories, revenue, margin, coverage = zip(*rows)
    money = pa.decimal128(12, 2)
    return pa.table(
        {
            "fecha": pa.array(days, pa.date32()),
            "id_tienda": pa.array(stores, pa.int64()),
            "nombre_tienda": [f"Fixture store {item}" for item in stores],
            "categoria": list(categories),
            "facturacion_neta": pa.array([Decimal(item) for item in revenue], money),
            "margen_bruto": pa.array([Decimal(item) for item in margin], money),
            "completitud_pct": pa.array([float(item) for item in coverage], pa.float64()),
        }
    )


@pytest.fixture
def gold(tmp_path, monkeypatch):
    """A local Delta table read through the real reader; only the Azure sign-in is replaced."""
    path = str(tmp_path / "gold")
    write_deltalake(
        path,
        gold_rows(
            (date(2026, 1, 30), 1, "Home", "100.00", "40.00", 100),
            (date(2026, 1, 30), 2, "Garden", "50.50", "10.00", 100),
            (date(2026, 2, 2), 1, "Home", "25.25", "5.00", 50),
        ),
    )
    monkeypatch.setenv("CORTEX_RETAILSUR_LIVE_ENABLED", "1")
    monkeypatch.setenv("CORTEX_RETAILSUR_STORAGE_ACCOUNT", "teststorage")
    monkeypatch.setenv("CORTEX_AUTH", "managed_identity")

    @contextmanager
    def local_table(account, *, timeout=30):
        yield DeltaTable(path)

    monkeypatch.setattr(live_gold, "azure_table", local_table)
    return path


def test_gold_flows_from_source_to_investigation(gold, monkeypatch):
    with TestClient(app) as client:
        assert client.post(f"{HORIZON}/intelligence/live-gold/connect", json={}).status_code == 403
        connected = ok(client.post(f"{RETAIL}/intelligence/live-gold/connect", json={"agent_access": True}))
        assert connected["semantic_state"] == "draft" and len(connected["created_metrics"]) == 3
        again = ok(client.post(f"{RETAIL}/intelligence/live-gold/connect", json={"agent_access": True}))
        assert again["created_metrics"] == [] and again["connection_id"] == connected["connection_id"]
        ok(client.post(f"{RETAIL}/ontology/publish", json={"notes": "gold"}))

        revenue = metric(client, RETAIL, "live-net-revenue")
        assert revenue["execution_mode"] == "live"
        result = query(client, RETAIL, revenue)
        assert RESULT_FIELDS <= set(result)
        assert (result["value"], result["currency"], result["execution_mode"]) == ("175.75", "EUR", "live")
        source = result["provenance"]
        assert (source["source_resource"], source["source_version"]) == (live_gold.TABLE, "0")
        assert (source["data_from"], source["data_through"]) == ("2026-01-30", "2026-02-02")
        assert any("coverage" in item.lower() or "complete" in item.lower() for item in result["warnings"])
        days = revenue["compatible_date_properties"][0]["id"]
        months = query(client, RETAIL, revenue, date_property_id=days, time_granularity="month")["series"]
        assert [(item["key"], item["value"]) for item in months] == [("2026-01", "150.50"), ("2026-02", "25.25")]
        assert any("2026-02-02" in item for item in result["warnings"])
        for preset in ("executive", "finance", "operations", "analyst"):
            ok(client.patch(f"{RETAIL}/preferences", json={"dashboard": {"preset": preset, "widgets": []}}))
            board = ok(client.get(f"{RETAIL}/dashboard?period=28d&compare=previous_period"))
            assert all("could not be calculated" not in (item["message"] or "") for item in board["widgets"]), preset
        placeholder = metric(client, RETAIL, "recorded-net-revenue")
        refused = tool(client, RETAIL, "query_metric", metric_id=placeholder["id"])
        assert refused["data"]["value"] is None and any(revenue["id"] in item for item in refused["limitations"])
        rows = metric(client, RETAIL, "live-summary-rows")
        assert "not transactions" in rows["description"] and query(client, RETAIL, rows)["value"] == "3"

        # Every consumer sees the same number, and nobody can browse Gold rows as if they were business records.
        overview = ok(client.get(f"{RETAIL}/intelligence/overview"))
        assert next(item for item in overview["kpis"] if item["metric_id"] == revenue["id"])["value"] == "175.75"
        asked = tool(client, RETAIL, "query_metric", metric_id=revenue["id"])
        assert (asked["data"]["value"], asked["data"]["execution_mode"]) == ("175.75", "live")
        assert asked["data"]["source"]["version"] == "0"
        assert client.post(f"{RETAIL}/intelligence/drilldown", json={"metric_id": revenue["id"]}).status_code == 422
        entity = client.get(f"{RETAIL}/entities/{connected['entity_type_id']}/records")
        assert "Fixture store" not in entity.text

        case = ok(client.post(f"{RETAIL}/investigations", json={"title": "Gold revenue"}), 201)["id"]
        attach = {"kind": "analytical_metric", "query": {"metric_id": revenue["id"]}}
        first = ok(client.post(f"{RETAIL}/investigations/{case}/evidence", json=attach), 201)
        assert first["provenance"] == "verified_live" and first["snapshot"]["source_version"] == "0"

        write_deltalake(gold, gold_rows((date(2026, 3, 1), 1, "Home", "9.00", "1.00", 100)), mode="overwrite")
        second = ok(client.post(f"{RETAIL}/investigations/{case}/evidence", json=attach), 201)
        assert (second["snapshot"]["value"], second["snapshot"]["source_version"]) == ("9.00", "1")

        def offline(*_args, **_kwargs):
            raise RuntimeError("sensitive-token")

        monkeypatch.setattr(live_gold, "azure_table", offline)
        failed = client.post(f"{RETAIL}/intelligence/query", json={"metric_id": revenue["id"]})
        assert failed.json()["execution_mode"] == "unavailable" and failed.json()["value"] is None
        assert "sensitive-token" not in failed.text
        third = ok(client.post(f"{RETAIL}/investigations/{case}/evidence", json=attach), 201)
        assert third["provenance"] == "unavailable"
        kept = {item["id"]: item for item in ok(client.get(f"{RETAIL}/investigations/{case}/evidence"))["evidence"]}
        assert kept[first["id"]]["snapshot"]["value"] == "175.75" and kept[first["id"]]["content_hash"] == first["content_hash"]


@pytest.fixture
def databricks(monkeypatch):
    """Unity Catalog and a SQL Warehouse behind the HTTP seam. `calls` records what would reach Azure."""
    state = {"warehouse": "RUNNING", "calls": [], "rows": []}
    for name, value in {
        "CORTEX_LIVE_INTEGRATIONS": "1",
        "CORTEX_DATABRICKS_HOST": "adb-1.1.azuredatabricks.net",
        "CORTEX_DATABRICKS_WAREHOUSE_ID": "wh1",
        "CORTEX_DATABRICKS_ALLOWED_CATALOGS": "main",
        "CORTEX_DATABRICKS_ALLOW_COMPUTE": "1",
        "CORTEX_AUTH": "managed_identity",
    }.items():
        monkeypatch.setenv(name, value)

    def http(_context, method, url, _token, body):
        state["calls"].append((method, url, body))
        if "/unity-catalog/tables/" in url:
            types = {"order_id": "STRING", "sold_on": "DATE", "region": "STRING", "amount": "DECIMAL", "currency": "STRING"}
            return {"columns": [{"name": name, "type_name": kind} for name, kind in types.items()]}
        if url.endswith("/warehouses/wh1"):
            return {"state": state["warehouse"]}
        assert method == "POST" and url.endswith("/sql/statements")
        return {"status": {"state": "SUCCEEDED"}, "result": {"data_array": state["rows"]}}

    monkeypatch.setattr(azure, "_entra_token", lambda *_args: "token")
    monkeypatch.setattr(azure, "_http_json", http)
    return state


def publish_databricks_metric(client: TestClient) -> dict:
    def connect(binding: str) -> str:
        return ok(client.post(f"{HORIZON}/connections", json={"name": binding, "binding_id": binding}), 201)["id"]

    connect("binding.databricks.sql")
    unity = connect("binding.databricks.unity")
    dataset = client.post(
        f"{HORIZON}/connections/{unity}/assets/main.gold.orders/register",
        json={"asset_id": "main.gold.orders", "data_policy_acknowledged": True},
    ).json()
    columns = {item["name"]: item["id"] for item in ok(client.get(f"{HORIZON}/datasets/{dataset['id']}/schema"))["columns"]}
    kinds = {"order_id": "identifier", "sold_on": "date", "region": "category", "amount": "currency_amount", "currency": "category"}
    entity = ok(
        client.post(
            f"{HORIZON}/ontology/entities",
            json={
                "name": "Order", "slug": "order", "plural_name": "Orders", "dataset_id": dataset["id"],
                "identity_property_slug": "order-id", "identity_confirmed": True,
                "properties": [
                    {"name": name, "slug": name.replace("_", "-"), "semantic_type": kind, "column_id": columns[name],
                     "is_identifier": name == "order_id", "required": name == "order_id"}
                    for name, kind in kinds.items()
                ],
            },
        ),
        201,
    )
    ids = {item["slug"]: item["id"] for item in entity["properties"]}
    ok(
        client.post(
            f"{HORIZON}/ontology/metrics",
            json={"name": "Order value", "slug": "order-value", "entity_type_id": entity["id"], "aggregation": "sum",
                  "measure_property_id": ids["amount"], "currency_property_id": ids["currency"]},
        ),
        201,
    )
    ok(client.post(f"{HORIZON}/ontology/publish", json={"notes": "databricks"}))
    return {**metric(client, HORIZON, "order-value"), "ids": ids}


def test_databricks_metric_is_governed_and_fails_closed(databricks, monkeypatch):
    with TestClient(app) as client:
        order_value = publish_databricks_metric(client)
        ids = order_value["ids"]
        databricks["rows"] = [
            ["1", None, "30.00", "3", "3", "1", "EUR", "3"],
            ["0", "ES", "20.00", "2", "2", "1", "EUR", "2"],
            ["0", "PT", "10.00", "1", "1", "1", "EUR", "1"],
        ]
        hostile = "ES'; DROP TABLE orders --"
        grouped = query(
            client, HORIZON, order_value, group_by_property_ids=[ids["region"]],
            filters=[{"property_id": ids["region"], "operator": "neq", "value": hostile}],
        )
        assert RESULT_FIELDS <= set(grouped)
        assert (grouped["execution_mode"], grouped["currency"], grouped["matching_row_count"]) == ("live", "EUR", 3)
        assert [(item["key"], item["value"]) for item in grouped["series"]] == [("ES", "20.00"), ("PT", "10.00")]
        statement = databricks["calls"][-1][2]
        assert "`main`.`gold`.`orders`" in statement["statement"] and "DROP" not in statement["statement"]
        assert statement["parameters"][0]["value"] == hostile

        databricks["rows"] = [["1", None, "30.00", "3", "3", "2", "EUR", "3"]]
        assert query(client, HORIZON, order_value)["value"] is None  # amounts in two currencies are never added up

        # The agent needs its own permission on the connection.
        denied = tool(client, HORIZON, "query_metric", metric_id=order_value["id"])
        assert denied["data"]["execution_mode"] == "blocked" and denied["data"]["reason_code"] == "agent_access_denied"

        # A stopped warehouse is reported. It is neither started nor replaced by other data.
        databricks["warehouse"] = "STOPPED"
        databricks["calls"].clear()
        stopped = query(client, HORIZON, order_value)
        assert (stopped["execution_mode"], stopped["value"], stopped["series"]) == ("unavailable", None, [])
        assert stopped["reason_code"] == "compute_unavailable"
        assert all(method == "GET" for method, _url, _body in databricks["calls"])
        assert query(client, HORIZON, metric(client, HORIZON, "total-booking-records"))["value"] == "40"
        sql = next(item for item in ok(client.get(f"{HORIZON}/connections"))["connections"] if item["provider_type"] == "databricks_sql")
        assert {item["capability"]: item["state"] for item in sql["readiness"]}["semantic_query"] == "compute_unavailable"

        monkeypatch.setenv("CORTEX_DATABRICKS_ALLOW_COMPUTE", "0")
        databricks["calls"].clear()
        assert query(client, HORIZON, order_value)["execution_mode"] == "blocked"
        assert databricks["calls"] == []

        # Another workspace cannot reach the metric.
        assert query(client, RETAIL, order_value)["status"] == "invalid_metric"


def test_synthetic_and_documented_sources_never_read_as_live():
    with TestClient(app) as client:
        bookings = query(client, HORIZON, metric(client, HORIZON, "total-booking-records"))
        assert RESULT_FIELDS <= set(bookings)
        assert (bookings["value"], bookings["execution_mode"]) == ("40", "synthetic")
        modes = {item["execution_mode"] for item in ok(client.get(f"{RETAIL}/intelligence/metrics"))["metrics"]}
        assert modes and "live" not in modes and "synthetic" not in modes
        for base in (RETAIL, HORIZON):
            assert ok(client.get(f"{base}/operations/overview"))["azure_live"] is False


def test_adf_runs_are_observed_apart_from_history(monkeypatch):
    for name, value in {
        "CORTEX_LIVE_INTEGRATIONS": "1",
        "CORTEX_ADF_SUBSCRIPTION_ID": "sub",
        "CORTEX_ADF_RESOURCE_GROUP": "group",
        "CORTEX_ADF_FACTORY_NAME": "factory",
        "CORTEX_AUTH": "managed_identity",
    }.items():
        monkeypatch.setenv(name, value)
    now = datetime.now(timezone.utc)
    calls = []

    def http(_context, method, url, _token, body):
        calls.append((method, url))
        run = {"pipelineName": "pl_gold", "runStart": (now - timedelta(hours=1)).isoformat(), "runEnd": now.isoformat(), "durationInMs": 3_600_000}
        return {
            "value": [
                {**run, "runId": "r-2", "status": "Failed", "message": "ErrorCode=UserErrorX,'abfss://private@account/path'"},
                {**run, "runId": "r-1", "status": "Succeeded", "runStart": (now - timedelta(hours=9)).isoformat()},
            ]
        }

    monkeypatch.setattr(azure, "_entra_token", lambda *_args: "token")
    monkeypatch.setattr(azure, "_http_json", http)
    with TestClient(app) as client:
        connection = ok(client.post(f"{RETAIL}/connections", json={"name": "Factory", "binding_id": "binding.adf.factory"}), 201)
        before = ok(client.get(f"{RETAIL}/operations/observed-runs"))
        assert before["runs"] == [] and before["sources"][0]["state"] == "unverified" and calls == []
        history = ok(client.get(f"{RETAIL}/operations/pipelines"))
        for _ in range(2):  # asking twice must not duplicate a run
            seen = client.post(f"{RETAIL}/operations/observed-runs/refresh")
        body = ok(seen)
        assert [(item["run_id"], item["status"]) for item in body["runs"]] == [("r-2", "failed"), ("r-1", "succeeded")]
        assert body["runs"][0]["error"] == "UserErrorX" and "abfss" not in seen.text
        assert body["runs"][0]["duration_ms"] == 3_600_000 and body["runs"][0]["provenance"] == "verified_live"
        assert all(url.split("?")[0].endswith("/queryPipelineRuns") for _method, url in calls)
        assert ok(client.get(f"{RETAIL}/operations/pipelines")) == history
        assert ok(client.get(f"{RETAIL}/operations/overview"))["azure_live"] is True
        assert ok(client.get(f"{HORIZON}/operations/observed-runs"))["runs"] == []

        # The agent sees nothing from a connection it may not use.
        status = tool(client, RETAIL, "get_data_operations_overview")
        assert "r-2" not in str(status) and status["data"].get("azure_live") is not True

        case = ok(client.post(f"{RETAIL}/investigations", json={"title": "Failed run"}), 201)["id"]
        evidence = ok(
            client.post(
                f"{RETAIL}/investigations/{case}/evidence",
                json={"kind": "operational_observation", "resource_id": body["runs"][0]["observation_id"]},
            ),
            201,
        )
        assert evidence["provenance"] == "verified_live" and evidence["href"].endswith("/data/pipelines")

        def down(*_args, **_kwargs):
            raise TimeoutError

        monkeypatch.setattr(azure, "_http_json", down)
        after = ok(client.post(f"{RETAIL}/operations/observed-runs/refresh"))
        assert after["sources"][0]["state"] == "degraded" and len(after["runs"]) == 2
        assert after["sources"][0]["connection_id"] == connection["id"]


def test_horizon_decision_journey():
    with TestClient(app) as client:
        listed = tool(client, HORIZON, "list_business_metrics")["data"]["metrics"]
        booking = next(item for item in listed if item["slug"] == "total-booking-records")
        assert booking["execution_mode"] == "synthetic" and booking["group_by"]
        answer = tool(client, HORIZON, "query_metric", metric_id=booking["id"])
        assert answer["data"]["value"] == "40" and answer["evidence_references"][0]["source_reference"]
        assert tool(client, HORIZON, "search_entities", query="guest")["status"] == "ok"
        overview = tool(client, HORIZON, "get_workspace_overview")
        assert overview["data"]["connections"] and overview["data"]["kpis"][0]["execution_mode"] == "synthetic"

        case = ok(client.post(f"{HORIZON}/investigations", json={"title": "Booking volume"}), 201)["id"]
        attached = ok(
            client.post(
                f"{HORIZON}/investigations/{case}/evidence",
                json={"kind": "analytical_metric", "query": {"metric_id": booking["id"]}},
            ),
            201,
        )
        assert attached["snapshot"]["execution_mode"] == "synthetic"
        proposal = ok(
            client.post(
                f"{HORIZON}/proposals",
                json={
                    "action_id": "investigation.follow_up",
                    "payload": {"investigation_id": case, "description": "Review the booking mix."},
                    "justification": "Bookings were observed through the published metric.",
                    "origin": {"kind": "investigation", "investigation_id": case},
                },
            ),
            201,
        )
        route = f"{HORIZON}/proposals/{proposal['id']}"
        assert client.post(f"{route}/execute").status_code in {403, 409, 422}  # nothing runs before review
        ok(client.post(f"{route}/validate"))
        assert ok(client.post(f"{route}/submit"))["status"] == "pending_approval"
        names = {item["name"] for item in ok(client.get(f"{HORIZON}/agent/tools"))["tools"]}
        assert not any("approve" in name or "execute" in name for name in names)
