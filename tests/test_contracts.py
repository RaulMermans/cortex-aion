from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_structural_contract_rules():
    with TestClient(app) as client:
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        quality = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "quality-issues"
        )
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{quality['id']}/contracts",
            json={
                "name": "Quality baseline",
                "rules": [
                    {"kind": "required_column", "column": "booking_id"},
                    {"kind": "required_column", "column": "missing_col"},
                    {"kind": "expected_type", "column": "booking_id", "expected_type": "string"},
                    {"kind": "non_null", "column": "guest_id"},
                    {"kind": "unique", "column": "booking_id"},
                    {"kind": "numeric_range", "column": "amount", "minimum": 0, "maximum": 1000},
                    {"kind": "allowed_values", "column": "currency", "values": ["EUR"]},
                ],
            },
        )
        assert created.status_code == 201
        result = client.post(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{quality['id']}/validate",
            json={"contract_id": created.json()["id"]},
        )
        assert result.status_code == 200
        by_id = {item["rule_id"]: item for item in result.json()["results"]}
        rules = created.json()["rules"]
        mapped = {rule["kind"] + ":" + rule["column"]: None for rule in rules}
        results = result.json()["results"]
        required_ok = next(item for item in results if item["column"] == "booking_id" and item["kind"] == "required_column")
        required_missing = next(item for item in results if item["column"] == "missing_col")
        non_null = next(item for item in results if item["kind"] == "non_null")
        unique = next(item for item in results if item["kind"] == "unique")
        allowed = next(item for item in results if item["kind"] == "allowed_values")
        assert required_ok["status"] == "pass"
        assert required_missing["status"] == "fail"
        assert non_null["status"] == "fail"
        assert non_null["violation_count"] == 1
        assert unique["status"] == "fail"
        assert unique["violation_count"] == 1
        assert allowed["status"] == "fail"
        _ = mapped, by_id


def test_external_contract_not_evaluated():
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        ventas = next(
            item
            for item in client.get(f"/api/v1/workspaces/{retail['id']}/datasets").json()["datasets"]
            if item["slug"] == "ventas-2026-10"
        )
        created = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{ventas['id']}/contracts",
            json={"name": "External", "rules": [{"kind": "required_column", "column": "id_tique"}]},
        )
        result = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{ventas['id']}/validate",
            json={"contract_id": created.json()["id"]},
        )
        assert result.json()["results"][0]["status"] == "not_evaluated"
        assert result.json()["results"][0]["violation_count"] is None
