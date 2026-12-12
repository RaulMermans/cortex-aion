from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.operations.evidence import ORIGINAL_TRANSACTION_LINES, RECONCILIATION_IDENTITY, STORES_TOTAL, STORES_WITH_SOURCE_31_OCT
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def test_investigation_lifecycle_and_resolution_rules():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations",
            json={
                "title": "Booking completeness review",
                "business_question": "Are cancelled bookings distorting occupancy?",
                "category": "business_performance",
                "priority": "medium",
            },
        )
        assert created.status_code == 201
        investigation = created.json()
        assert investigation["status"] == "open"
        assert investigation["reference"].startswith("INV-")
        blocked = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}/transition",
            json={"status": "resolved"},
        )
        assert blocked.status_code == 422
        client.patch(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}",
            json={
                "outcome_statement": "Cancelled bookings are visible in the published metric.",
                "limitations": "Synthetic data only.",
                "no_decision_reason": "No operational change is required in this demonstration.",
            },
        )
        resolved = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}/transition",
            json={"status": "resolved"},
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "resolved"
        assert resolved.json()["closed_at"]
        reopened = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}/transition",
            json={"status": "investigating"},
        )
        assert reopened.json()["status"] == "investigating"
        assert reopened.json()["closed_at"] is None
        decision = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}/decisions",
            json={
                "statement": "Keep cancelled bookings in the occupancy denominator.",
                "rationale": "The metric definition already documents the filter.",
                "status": "recorded",
            },
        )
        assert decision.status_code == 201
        superseded = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}/decisions",
            json={
                "statement": "Revisit occupancy filters after the next published revision.",
                "rationale": "A later definition may exclude cancelled bookings.",
                "status": "recorded",
                "supersedes_id": decision.json()["id"],
            },
        )
        assert superseded.status_code == 201
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}").json()
        statuses = {item["id"]: item["status"] for item in listed["decisions"]}
        assert statuses[decision.json()["id"]] == "superseded"
        assert statuses[superseded.json()["id"]] == "recorded"
        archived = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{investigation['id']}/transition",
            json={"status": "archived"},
        )
        assert archived.json()["status"] == "archived"
        assert archived.json()["decisions"]


def test_evidence_integrity_immutable_snapshots():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations",
            json={"title": "Metric snapshot", "business_question": "What is booking volume?"},
        ).json()
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        metric = next(item for item in metrics if "booking" in item["name"].lower())
        attached = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
            json={
                "kind": "analytical_metric",
                "query": {"metric_id": metric["id"], "ontology_revision_id": metric["ontology_revision_id"]},
            },
        )
        assert attached.status_code == 201
        evidence = attached.json()
        assert evidence["ontology_revision_id"] == metric["ontology_revision_id"]
        assert evidence["dataset_version_id"]
        assert evidence["snapshot"]["value"]
        assert "client_value" not in evidence["snapshot"]
        first_hash = evidence["content_hash"]
        again = client.get(f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence").json()["evidence"]
        assert again[0]["content_hash"] == first_hash
        assert again[0]["snapshot"]["value"] == evidence["snapshot"]["value"]
        rejected = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
            json={"kind": "manual_note"},
        )
        assert rejected.status_code == 422
        note = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
            json={"kind": "manual_note", "note": "I think bookings look low."},
        ).json()
        assert note["user_provided"] is True
        assert note["provenance"] == "unavailable"


def test_reasoning_records_and_report_generation():
    with TestClient(app) as client:
        retail = _ws(client, RETAILSUR_SLUG)
        listed = client.get(f"/api/v1/workspaces/{retail['id']}/investigations").json()["investigations"]
        coverage = next(item for item in listed if "coverage" in item["title"].lower())
        detail = client.get(f"/api/v1/workspaces/{retail['id']}/investigations/{coverage['id']}").json()
        assert detail["demonstration"] is True
        assert any("incomplete source export" in item["statement"].lower() for item in detail["hypotheses"])
        assert all(item["demonstration"] for item in detail["hypotheses"])
        assert any(item["assessment"] == "observed_fact" for item in detail["findings"])
        assert any(item["status"] == "proposed" for item in detail["decisions"])
        assert RECONCILIATION_IDENTITY in detail["findings"][0]["statement"]
        assert str(STORES_WITH_SOURCE_31_OCT) in detail["findings"][0]["statement"]
        report = client.get(
            f"/api/v1/workspaces/{retail['id']}/investigations/{coverage['id']}/report",
            params={"format": "markdown"},
        )
        assert report.status_code == 200
        text = report.text
        assert "demonstration" in text.lower()
        assert "does not authorize" in text.lower() or "does not execute" in text.lower()
        json_report = client.get(f"/api/v1/workspaces/{retail['id']}/investigations/{coverage['id']}/report").json()
        assert json_report["investigation"]["reference"] == detail["reference"]
        context = client.get(f"/api/v1/workspaces/{retail['id']}/investigations/{coverage['id']}/context").json()
        assert context["agent_status"] == "not_configured"
        assert context["untrusted_user_text"] is True
        assert not any("password" in str(context).lower() for _ in [0])
        finding = client.post(
            f"/api/v1/workspaces/{retail['id']}/investigations/{coverage['id']}/findings",
            json={"statement": "This is presented as a fact without evidence.", "assessment": "observed_fact"},
        )
        assert finding.status_code == 422
        modules = client.get(f"/api/v1/workspaces/{retail['id']}").json()["modules"]
        investigations = next(item for item in modules if item["id"] == "investigations")
        assert investigations["implementation_status"] == "implemented"
        assert investigations["availability"] == "enabled"
        _ = ORIGINAL_TRANSACTION_LINES
        _ = STORES_TOTAL


def test_security_isolation_and_bounded_snapshots(monkeypatch):
    with TestClient(app) as client:
        retail = _ws(client, RETAILSUR_SLUG)
        horizon = _ws(client, HORIZON_SLUG)
        retail_inv = client.get(f"/api/v1/workspaces/{retail['id']}/investigations").json()["investigations"][0]
        horizon_inv = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/investigations").json()["investigations"]
            if "contract" in item["title"].lower()
        )
        leak = client.get(f"/api/v1/workspaces/{horizon['id']}/investigations/{retail_inv['id']}")
        assert leak.status_code == 404
        retail_detail = client.get(f"/api/v1/workspaces/{retail['id']}/investigations/{retail_inv['id']}").json()
        stolen = retail_detail["evidence"][0]["id"]
        borrowed = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{horizon_inv['id']}/hypotheses",
            json={"statement": "Should not accept foreign evidence.", "supporting_evidence_ids": [stolen]},
        )
        assert borrowed.status_code in {404, 422}
        from sqlalchemy import select

        from app.db.models import IdentityRecord, MembershipRecord
        from app.db.session import session_scope

        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-inv") is None:
                session.add(IdentityRecord(id="viewer-inv", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-inv"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=horizon["id"], identity_id="viewer-inv", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-inv")
        blocked = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations",
            json={"title": "Viewer should not create", "business_question": "n/a"},
        )
        assert blocked.status_code == 403


def test_sprint07_lineage_alerts_provenance_and_non_destructive_seed():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        graph = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/lineage").json()
        metric = next(item for item in graph["nodes"] if item["kind"] == "metric" and "booking" in item["label"].lower())
        assert "ontology_revision_id" in metric["details"]
        assert metric["id"].startswith("metric:")
        versions = [item for item in graph["nodes"] if item["kind"] == "dataset_version"]
        assert versions
        sources = [item for item in graph["nodes"] if item["kind"] == "source"]
        assert any(item["provenance"] == "synthetic_demonstration" for item in sources)
        retail = _ws(client, RETAILSUR_SLUG)
        retail_graph = client.get(f"/api/v1/workspaces/{retail['id']}/operations/lineage").json()
        retail_sources = [item for item in retail_graph["nodes"] if item["kind"] == "source"]
        assert all(item["provenance"] != "historical_documented" or "documented" in str(item["details"]) for item in retail_sources)
        assert any(item["provenance"] == "unavailable" for item in retail_sources)
        alerts = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/alerts").json()["alerts"]
        assert all(not item["title"].startswith("Published mapping") or "ontology_revisions:" in (item["evidence_reference"] or "") for item in alerts)
        detail = client.get(f"/api/v1/workspaces/{horizon['id']}").json()
        modules = [item for item in detail["configuration"]["enabled_modules"] if item == "data.pipelines"]
        assert modules
        disabled = [item for item in detail["configuration"]["enabled_modules"] if item != "data.pipelines"]
        patched = client.patch(
            f"/api/v1/workspaces/{horizon['id']}/configuration",
            json={"enabled_modules": disabled},
        )
        assert patched.status_code == 200
        assert "data.pipelines" not in patched.json()["configuration"]["enabled_modules"]
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        enabled = client.get(f"/api/v1/workspaces/{horizon['id']}").json()["configuration"]["enabled_modules"]
        assert "data.pipelines" not in enabled
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/investigations").json()["investigations"]
        assert any("contract" in item["title"].lower() for item in listed)
