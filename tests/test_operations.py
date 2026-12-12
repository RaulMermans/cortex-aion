from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.operations.evidence import (
    ORIGINAL_TRANSACTION_LINES,
    QUARANTINED_LINES,
    RECONCILIATION_IDENTITY,
    SILVER_TRANSACTION_LINES,
)
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def test_operational_evidence_and_unknown_run_fields():
    with TestClient(app) as client:
        retail = _ws(client, RETAILSUR_SLUG)
        overview = client.get(f"/api/v1/workspaces/{retail['id']}/operations/overview").json()
        assert overview["azure_live"] is False
        pipelines = client.get(f"/api/v1/workspaces/{retail['id']}/operations/pipelines").json()["pipelines"]
        lakehouse = next(item for item in pipelines if "lakehouse" in item["name"].lower())
        assert lakehouse["provenance"]["provenance"] == "historical_documented"
        detail = client.get(f"/api/v1/workspaces/{retail['id']}/operations/pipelines/{lakehouse['id']}").json()
        assert detail["topology"]["nodes"]
        runs = client.get(
            f"/api/v1/workspaces/{retail['id']}/operations/pipelines/{lakehouse['id']}/runs"
        ).json()["runs"]
        assert len(runs) == 1
        run = client.get(f"/api/v1/workspaces/{retail['id']}/operations/runs/{runs[0]['id']}").json()
        assert run["status"] == "succeeded"
        assert run["started_at"] is None
        assert run["completed_at"] is None
        assert run["duration_ms"] is None
        assert run["provenance"]["provenance"] == "historical_documented"
        assert run["output_stats"]["silver_transaction_lines"] == SILVER_TRANSACTION_LINES
        assert run["output_stats"]["quarantined_lines"] == QUARANTINED_LINES
        assert all(stage["status"] == "unknown" for stage in run["stages"])
        observations = client.get(f"/api/v1/workspaces/{retail['id']}/operations/observations").json()["observations"]
        originals = next(item for item in observations if item["title"] == "Original transaction lines")
        assert originals["value"]["value"] == ORIGINAL_TRANSACTION_LINES
        assert originals["provenance"] == "historical_documented"
        assert RECONCILIATION_IDENTITY in str(originals["value"])
        quality = client.get(f"/api/v1/workspaces/{retail['id']}/operations/quality").json()
        quarantine = next(item for item in quality["quarantine"] if "682" in item["notes"] or item["record_count"] == QUARANTINED_LINES)
        assert quarantine["accessible"] is False
        assert quarantine["provenance"] == "historical_documented"
        providers = client.get(f"/api/v1/workspaces/{retail['id']}/operations/providers").json()["providers"]
        adf = next(item for item in providers if item["id"] == "azure.data_factory.monitor")
        assert adf["connectivity"] == "unverified"
        assert adf["provenance"] != "verified_live"
        foundry = next(item for item in providers if item["id"] == "foundry.agent")
        assert foundry["configuration_status"] == "not_configured"


def test_quality_aggregation_and_horizon_local_results():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        quality = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/quality").json()
        assert quality["datasets_total"] >= 6
        assert quality["datasets_with_profiles"] + quality["datasets_without_profiles"] == quality["datasets_total"]
        assert "active datasets" in quality["denominators"]["datasets_with_profiles"]
        failed = [item for item in quality["rules"] if item["status"] == "fail"]
        assert failed
        assert all(item["provenance"] == "locally_observed" for item in failed)
        unique = next(item for item in failed if item["kind"] == "unique")
        assert unique["violation_count"] == 1
        assert unique["dataset_slug"] == "quality-issues"
        local_q = next(item for item in quality["quarantine"] if item["kind"] == "contract_violations")
        assert local_q["accessible"] is True
        assert "not quarantined" in local_q["notes"].lower() or "not necessarily" in quality["limitations"][0].lower() or "not quarantined" in local_q["notes"]
        pipelines = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/pipelines").json()["pipelines"]
        synth = next(item for item in pipelines if item["provenance"]["provenance"] == "synthetic_demonstration")
        run = client.get(
            f"/api/v1/workspaces/{horizon['id']}/operations/pipelines/{synth['id']}/runs"
        ).json()["runs"][0]
        assert run["status"] == "failed"
        assert run["started_at"] is None
        onboard = next(item for item in pipelines if item["category"] == "local_onboarding")
        assert onboard["provenance"]["provenance"] == "locally_observed"


def test_lineage_metric_to_dataset_is_workspace_scoped():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        graph = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/lineage").json()
        metric = next(item for item in graph["nodes"] if item["kind"] == "metric" and "booking" in item["label"].lower())
        version = next(item for item in graph["nodes"] if item["kind"] == "dataset_version")
        selected = client.get(
            f"/api/v1/workspaces/{horizon['id']}/operations/lineage",
            params={"asset_id": metric["id"]},
        ).json()
        assert selected["selected_id"] == metric["id"]
        assert any("semantic" in edge["edge_type"] or edge["edge_type"] == "analytical_consumption" for edge in selected["edges"])
        leak = client.get(
            f"/api/v1/workspaces/{retail['id']}/operations/lineage",
            params={"asset_id": metric["id"]},
        ).json()
        assert all(node["id"] != metric["id"] for node in leak["nodes"])
        forbidden = client.get(f"/api/v1/workspaces/{retail['id']}/operations/pipelines/{graph['nodes'][0]['id'].split(':')[-1]}")
        assert forbidden.status_code in {404, 422}
        _ = version


def test_freshness_alerts_ack_and_unavailable_evidence(monkeypatch):
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        freshness = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/freshness").json()["datasets"]
        bookings = next(item for item in freshness if item["dataset_slug"] == "bookings")
        assert bookings["state"] == "fresh"
        assert bookings["basis"] == "last_dataset_version"
        assert bookings["observed_at"] is not None
        retail_fresh = client.get(f"/api/v1/workspaces/{retail['id']}/operations/freshness").json()["datasets"]
        ventas = next(item for item in retail_fresh if item["dataset_slug"] == "ventas-2026-10")
        assert ventas["state"] == "unknown"
        assert ventas["provenance"] == "unavailable"
        datasets = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
        quality_ds = next(item for item in datasets if item["slug"] == "quality-issues")
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/operations/freshness",
            json={
                "dataset_id": quality_ds["id"],
                "basis": "last_dataset_version",
                "expected_interval_seconds": 60,
                "warning_threshold_seconds": 30,
            },
        )
        assert created.status_code == 201
        rejected = client.post(
            f"/api/v1/workspaces/{horizon['id']}/operations/freshness",
            json={
                "dataset_id": quality_ds["id"],
                "basis": "last_verified_source_update",
                "expected_interval_seconds": 3600,
                "warning_threshold_seconds": 60,
            },
        )
        assert rejected.status_code == 422
        alerts = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/alerts").json()["alerts"]
        failed = next(item for item in alerts if item["category"] in {"contract_failed", "pipeline_failed"})
        first_id = failed["id"]
        again = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/alerts").json()["alerts"]
        assert next(item for item in again if item["category"] == failed["category"] and item["resource_id"] == failed["resource_id"])["id"] == first_id
        ack = client.post(f"/api/v1/workspaces/{horizon['id']}/operations/alerts/{first_id}/acknowledge", json={})
        assert ack.status_code == 200
        assert ack.json()["acknowledged"] is True
        assert ack.json()["active"] is True
        leak = client.post(f"/api/v1/workspaces/{retail['id']}/operations/alerts/{first_id}/acknowledge", json={})
        assert leak.status_code == 404
        from sqlalchemy import select

        from app.db.models import IdentityRecord, MembershipRecord
        from app.db.session import session_scope

        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-ops") is None:
                session.add(IdentityRecord(id="viewer-ops", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-ops"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=horizon["id"], identity_id="viewer-ops", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-ops")
        blocked = client.post(
            f"/api/v1/workspaces/{horizon['id']}/operations/pipelines",
            json={
                "name": "Should fail",
                "provider_kind": "local_application",
                "category": "local_onboarding",
            },
        )
        assert blocked.status_code == 403
        context = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/context").json()
        assert context["agent_status"] == "not_configured"
        assert "properties" not in context


def test_related_records_unavailable_and_invalid_direction():
    with TestClient(app) as client:
        retail = _ws(client, RETAILSUR_SLUG)
        catalog = client.get(f"/api/v1/workspaces/{retail['id']}/entities").json()
        customer = next(item for item in catalog["entities"] if item["slug"] == "customer")
        listed = client.post(
            f"/api/v1/workspaces/{retail['id']}/entities/{customer['id']}/records/query",
            json={},
        ).json()
        assert listed["availability"] != "available"
        horizon = _ws(client, HORIZON_SLUG)
        detail = client.get(f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001").json()
        bookings = next(item for item in detail["relationships"] if item["other_entity_slug"] == "booking")
        inverse = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001/related/query",
            json={"relationship_id": bookings["relationship_id"], "direction": "inverse"},
        )
        assert inverse.status_code == 422
        ok = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001/related/query",
            json={"relationship_id": bookings["relationship_id"], "direction": "forward"},
        )
        assert ok.status_code == 200
        assert ok.json()["total"] == bookings["related_count"]
        missing = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001/related/query",
            json={"relationship_id": "missing", "direction": "forward"},
        )
        assert missing.status_code == 422
        leak = client.get(f"/api/v1/workspaces/{retail['id']}/operations/overview")
        assert leak.status_code == 200
        assert leak.json()["pipelines"] >= 1
        other = client.get(
            f"/api/v1/workspaces/{retail['id']}/operations/pipelines/{bookings['relationship_id']}"
        )
        assert other.status_code == 404
