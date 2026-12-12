from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient

from app.compare import apply_typed_filter, parse_decimal
from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def test_preflight_semantics_and_entity_resolution():
    assert apply_typed_filter("10.0", "eq", "10.00", semantic_type="decimal")
    assert apply_typed_filter("10.0", "eq", "10.00", semantic_type="currency_amount")
    assert not apply_typed_filter("0010", "eq", "10", semantic_type="identifier")
    assert parse_decimal("Infinity") is None
    assert parse_decimal(float("nan")) is None

    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        total = next(item for item in metrics if item["slug"] == "total-booking-records")
        net = next(item for item in metrics if item["slug"] == "net-booking-value-non-cancelled")
        client.patch(
            f"/api/v1/workspaces/{horizon['id']}/ontology/metrics/{net['id']}",
            json={"definition_status": "definition_only"},
        )
        still = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={"metric_id": net["id"]},
        ).json()
        assert still["status"] == "ok"
        assert still["currency"] == "EUR"
        assert Decimal(still["value"]) == Decimal("7885.00")

        bad_drill = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/drilldown",
            json={"metric_id": total["id"], "group_by_property_ids": ["not-a-property"]},
        )
        assert bad_drill.status_code == 422

        catalog = client.get(f"/api/v1/workspaces/{horizon['id']}/entities").json()
        assert catalog["status"] == "published"
        guest = next(item for item in catalog["entities"] if item["slug"] == "guest")
        assert guest["readiness"] == "available"
        assert guest["record_count"] == 24
        queried = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/{guest['id']}/records/query",
            json={"search": "G-0001", "page": 1, "page_size": 10},
        ).json()
        assert queried["total"] >= 1
        assert queried["records"][0]["record_identity"] == "G-0001"
        country = next(item for item in guest["properties"] if item["slug"] == "country")
        filtered = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/query",
            json={"filters": [{"property_id": country["id"], "operator": "eq", "value": "ES"}]},
        ).json()
        assert filtered["total"] > 0
        assert all(
            next(prop for prop in row["properties"] if prop["slug"] == "country")["formatted"] == "ES"
            for row in filtered["records"]
        )

        retail = _ws(client, RETAILSUR_SLUG)
        retail_catalog = client.get(f"/api/v1/workspaces/{retail['id']}/entities").json()
        customer = next(item for item in retail_catalog["entities"] if item["slug"] == "customer")
        assert customer["readiness"] in {"registered_not_connected", "unavailable", "missing_local_data", "unverified"}
        assert customer["record_count"] is None
        empty = client.post(
            f"/api/v1/workspaces/{retail['id']}/entities/{customer['id']}/records/query",
            json={},
        ).json()
        assert empty["records"] == []
        assert empty["availability"] != "available"


def test_relationship_navigation_and_identity():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        detail = client.get(f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001").json()
        assert detail["record"]["record_identity"] == "G-0001"
        bookings = next(item for item in detail["relationships"] if item["other_entity_slug"] == "booking")
        assert bookings["related_count"] and bookings["related_count"] > 0
        related = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001/related/query",
            json={"relationship_id": bookings["relationship_id"], "direction": "forward"},
        ).json()
        assert related["total"] == bookings["related_count"]
        booking_id = related["records"][0]["record_identity"]
        booking = client.get(
            f"/api/v1/workspaces/{horizon['id']}/entities/booking/records/{booking_id}"
        ).json()
        guest_rel = next(item for item in booking["relationships"] if item["other_entity_slug"] == "guest")
        assert guest_rel["related_count"] == 1
        missing = client.get(f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-9999")
        assert missing.status_code == 404
        invalid_rel = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001/related/query",
            json={"relationship_id": "missing"},
        )
        assert invalid_rel.status_code == 422


def test_contextual_intelligence_agrees_with_engine():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        detail = client.get(f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001").json()
        scoped = next(item for item in detail["contextual_metrics"] if item["slug"] == "total-booking-records")
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        total = next(item for item in metrics if item["slug"] == "total-booking-records")
        guest_prop = next(item for item in total["compatible_dimensions"] if item["slug"] == "guest-id")
        independent = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={
                "metric_id": total["id"],
                "filters": [{"property_id": guest_prop["id"], "operator": "eq", "value": "G-0001"}],
            },
        ).json()
        assert scoped["status"] == "ok"
        assert scoped["value"] == independent["value"]
        net = next((item for item in detail["contextual_metrics"] if "booking-value" in item["slug"]), None)
        if net is not None and net["status"] == "ok":
            assert net["currency"] == "EUR"
        assert detail["timeline"]


def test_segments_search_and_workspace_isolation(monkeypatch):
    from sqlalchemy import select

    from app.db.models import IdentityRecord, MembershipRecord
    from app.db.session import session_scope

    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        catalog = client.get(f"/api/v1/workspaces/{horizon['id']}/entities").json()
        guest = next(item for item in catalog["entities"] if item["slug"] == "guest")
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/segments",
            json={
                "name": "Spain guests",
                "entity_type_id": guest["id"],
                "search": "ES",
            },
        )
        assert created.status_code == 201
        segment = created.json()
        assert segment["uses_current_revision"] is True
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/entities/segments").json()["segments"]
        assert any(item["id"] == segment["id"] for item in listed)
        leak = client.get(f"/api/v1/workspaces/{retail['id']}/entities/segments/{segment['id']}")
        assert leak.status_code == 404
        search = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/search",
            json={"query": "G-0001"},
        ).json()
        assert any(item["record_identity"] == "G-0001" for item in search["hits"])
        retail_search = client.post(
            f"/api/v1/workspaces/{retail['id']}/entities/search",
            json={"query": "G-0001"},
        ).json()
        assert retail_search["hits"] == []
        context = client.get(
            f"/api/v1/workspaces/{horizon['id']}/entities/guest/records/G-0001/context"
        ).json()
        assert context["record_identity"] == "G-0001"
        assert context["agent_status"] == "not_configured"
        assert "properties" not in context
        client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/publish", json={"notes": "entity later"})
        stale = client.get(f"/api/v1/workspaces/{horizon['id']}/entities/segments/{segment['id']}").json()
        assert stale["uses_current_revision"] is False
        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-entity") is None:
                session.add(IdentityRecord(id="viewer-entity", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-entity"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=horizon["id"], identity_id="viewer-entity", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-entity")
        blocked = client.delete(f"/api/v1/workspaces/{horizon['id']}/entities/segments/{segment['id']}")
        assert blocked.status_code == 403
