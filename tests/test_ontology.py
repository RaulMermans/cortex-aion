from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def test_horizon_ontology_persists_validates_and_publishes():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        doc = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology").json()
        slugs = {item["slug"] for item in doc["entities"] if item["status"] == "active"}
        assert slugs >= {"guest", "property", "booking", "service", "service-transaction"}
        assert "quality-issues" not in slugs
        guest = next(item for item in doc["entities"] if item["slug"] == "guest")
        assert guest["identity_confirmed"] is True
        assert guest["dataset_mapping"]["mapping_status"] in {"validated", "draft"}
        report = client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/validate").json()
        assert report["structural_status"] == "pass"
        assert report["data_status"] == "pass"
        assert report["overall_status"] == "valid"
        identity = next(
            item
            for item in report["findings"]
            if item["entity_type_id"] == guest["id"] and "unique" in item["message"].lower()
        )
        assert identity["status"] == "pass"
        published = client.post(
            f"/api/v1/workspaces/{horizon['id']}/ontology/publish",
            json={"notes": "test publish"},
        ).json()
        assert published["revision_number"] >= 1
        revision_id = published["id"]
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        again = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology").json()
        assert {item["slug"] for item in again["entities"]} >= {"guest", "booking"}
        revisions = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology/revisions").json()["revisions"]
        assert any(item["id"] == revision_id for item in revisions)
        snapshot = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology/revisions/{revision_id}").json()
        assert snapshot["snapshot"]["entities"]
        context = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology/context").json()
        assert "untrusted" in " ".join(context["limitations"]).lower() or context["untrusted_author_fields"]
        assert "records" not in context


def test_invalid_relationship_identity_and_metric_definitions():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        guests = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "quality-issues"
        )
        schema = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}/schema").json()
        columns = {col["name"]: col["id"] for col in schema["columns"]}
        entity = client.post(
            f"/api/v1/workspaces/{horizon['id']}/ontology/entities",
            json={
                "name": "Quality booking",
                "slug": "quality-booking",
                "dataset_id": guests["id"],
                "identity_property_slug": "booking-id",
                "identity_confirmed": True,
                "properties": [
                    {
                        "name": "Booking ID",
                        "slug": "booking-id",
                        "semantic_type": "identifier",
                        "required": True,
                        "is_identifier": True,
                        "column_id": columns["booking_id"],
                    },
                    {
                        "name": "Guest ID",
                        "slug": "guest-id",
                        "semantic_type": "identifier",
                        "column_id": columns["guest_id"],
                    },
                ],
            },
        ).json()
        report = client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/validate").json()
        identity_fail = [
            item
            for item in report["findings"]
            if item["entity_type_id"] == entity["id"] and item["scope"] == "data" and item["status"] == "fail"
        ]
        assert identity_fail
        guest = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/ontology").json()["entities"]
            if item["slug"] == "guest"
        )
        rel = client.post(
            f"/api/v1/workspaces/{horizon['id']}/ontology/relationships",
            json={
                "name": "broken quality link",
                "cardinality": "one_to_one",
                "source_entity_type_id": guest["id"],
                "target_entity_type_id": entity["id"],
                "source_property_id": guest["identity_property_id"],
                "target_property_id": next(p["id"] for p in entity["properties"] if p["slug"] == "guest-id"),
            },
        )
        assert rel.status_code == 201
        report = client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/validate").json()
        assert any(item["relationship_id"] == rel.json()["id"] and item["status"] == "fail" for item in report["findings"])
        booking = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/ontology").json()["entities"]
            if item["slug"] == "booking"
        )
        status_prop = next(p for p in booking["properties"] if p["slug"] == "booking-status")
        bad_metric = client.post(
            f"/api/v1/workspaces/{horizon['id']}/ontology/metrics",
            json={
                "name": "Sum of statuses",
                "slug": "sum-of-statuses",
                "entity_type_id": booking["id"],
                "aggregation": "sum",
                "measure_property_id": status_prop["id"],
            },
        )
        assert bad_metric.status_code == 201
        report = client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/validate").json()
        assert any(item["metric_id"] == bad_metric.json()["id"] and item["status"] == "fail" for item in report["findings"])


def test_dataset_version_remap_and_workspace_isolation():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        guests = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "guests"
        )
        v2 = client.post(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}/versions",
            data={"data_policy_acknowledged": "true"},
            files={"file": ("guests-v2.csv", b"guest_id,guest_segment,country\nG-0001,leisure,ES\nG-0002,corporate,FR\n", "text/csv")},
        )
        assert v2.status_code == 201
        guest = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/ontology").json()["entities"]
            if item["slug"] == "guest"
        )
        assert guest["dataset_mapping"]["newer_version_available"] is True
        pinned = guest["dataset_mapping"]["dataset_version_id"]
        assert pinned != v2.json()["id"]
        migrated = client.post(
            f"/api/v1/workspaces/{horizon['id']}/ontology/entities/{guest['id']}/mapping/migrate",
            json={"dataset_version_id": v2.json()["id"]},
        ).json()
        assert migrated["dataset_mapping"]["dataset_version_id"] == v2.json()["id"]
        report = client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/validate").json()
        assert any(item["entity_type_id"] == guest["id"] for item in report["findings"])

        leak = client.get(f"/api/v1/workspaces/{retail['id']}/ontology/entities/{guest['id']}")
        assert leak.status_code == 404
        retail_doc = client.get(f"/api/v1/workspaces/{retail['id']}/ontology").json()
        assert all(item["slug"] != "guest" for item in retail_doc["entities"])
        customer = next(item for item in retail_doc["entities"] if item["slug"] == "customer")
        assert customer["dataset_mapping"]["availability"] == "registered_not_connected"
        retail_report = client.post(f"/api/v1/workspaces/{retail['id']}/ontology/validate").json()
        assert retail_report["data_status"] == "unavailable"
        assert retail_report["overall_status"] != "valid"
        context = client.get(f"/api/v1/workspaces/{retail['id']}/ontology/context").json()
        assert context["data_availability"]["customer"] == "registered_not_connected"


def test_viewer_cannot_publish_ontology(monkeypatch):
    from sqlalchemy import select

    from app.db.models import IdentityRecord, MembershipRecord
    from app.db.session import session_scope

    with TestClient(app) as client:
        retail = _ws(client, RETAILSUR_SLUG)
        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-local") is None:
                session.add(IdentityRecord(id="viewer-local", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-local"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=retail["id"], identity_id="viewer-local", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-local")
        blocked = client.post(f"/api/v1/workspaces/{retail['id']}/ontology/publish", json={})
        assert blocked.status_code == 403
        readable = client.get(f"/api/v1/workspaces/{retail['id']}/ontology")
        assert readable.status_code == 200
