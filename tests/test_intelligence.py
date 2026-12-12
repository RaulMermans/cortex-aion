from __future__ import annotations

import csv
import io
from decimal import Decimal

from fastapi.testclient import TestClient

from app.compare import apply_typed_filter
from app.datasets.horizon import bookings_csv, service_transactions_csv
from app.main import app
from app.ontology.validation import relationship_integrity
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def _horizon_reference():
    bookings = list(csv.DictReader(io.StringIO(bookings_csv().decode())))
    txns = list(csv.DictReader(io.StringIO(service_transactions_csv().decode())))
    active = [row for row in bookings if row["booking_status"] != "cancelled"]
    net = sum(Decimal(row["net_revenue"]) for row in active)
    ancillary = sum(Decimal(row["amount"]) for row in txns)
    return {
        "total_booking_records": len(bookings),
        "unique_guests": len({row["guest_id"] for row in bookings}),
        "net": net,
        "average": net / Decimal(len(active)),
        "ancillary": ancillary,
        "active": len(active),
    }


def test_typed_filters_and_many_to_one_cardinality():
    assert apply_typed_filter("2025-03-10", "gt", "2025-03-01", semantic_type="date")
    assert not apply_typed_filter("2025-03-10", "gt", "2025-03-01", semantic_type="text")
    assert apply_typed_filter("120.50", "gte", "120.5", semantic_type="currency_amount")
    assert apply_typed_filter("leisure", "eq", "leisure", semantic_type="category")
    # many-to-one: source FKs, target identities. Extra identity C must not fail.
    status, counts, _message = relationship_integrity(["A", "A", "B"], ["A", "B", "C"], "many_to_one")
    assert status == "pass"
    assert counts["unmatched_references"] == 0
    # unmatched FK still fails
    status, _counts, _message = relationship_integrity(["A", "Z"], ["A", "B"], "many_to_one")
    assert status == "fail"
    # one-to-many preserves previous unmatched-target behaviour
    status, counts, _message = relationship_integrity(["A", "B"], ["A", "C"], "one_to_many")
    assert status == "fail"
    assert counts["unmatched_references"] == 1


def test_published_revision_integrity_and_horizon_metrics():
    expected = _horizon_reference()
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        doc = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology").json()
        booking = next(item for item in doc["entities"] if item["slug"] == "booking")
        patched = client.patch(
            f"/api/v1/workspaces/{horizon['id']}/ontology/entities/{booking['id']}",
            json={"name": "Draft booking rename"},
        )
        assert patched.status_code == 200
        context = client.get(f"/api/v1/workspaces/{horizon['id']}/ontology/context").json()
        assert context["status"] == "published"
        published_booking = next(item for item in context["entities"] if item["slug"] == "booking")
        assert published_booking["name"] == "Booking"
        assert published_booking["name"] != "Draft booking rename"
        blank = client.post(
            "/api/v1/workspaces",
            json={
                "name": "Empty Co",
                "slug": "empty-co-bi",
                "industry": "general",
                "template": "blank",
            },
        ).json()
        unpublished = client.get(f"/api/v1/workspaces/{blank['id']}/ontology/context").json()
        assert unpublished["status"] == "unpublished"
        assert unpublished["entities"] == []
        unpublished_query = client.post(
            f"/api/v1/workspaces/{blank['id']}/intelligence/query",
            json={"metric_id": "missing"},
        ).json()
        assert unpublished_query["status"] == "unpublished"

        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        by_slug = {item["slug"]: item for item in metrics}

        def run(slug: str, **extra):
            return client.post(
                f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
                json={"metric_id": by_slug[slug]["id"], **extra},
            ).json()

        total = run("total-booking-records")
        assert total["status"] == "ok"
        assert total["value"] == str(expected["total_booking_records"])
        guests = run("unique-guests-with-bookings")
        assert guests["value"] == str(expected["unique_guests"])
        net = run("net-booking-value-non-cancelled")
        assert net["status"] == "ok"
        assert Decimal(net["value"]) == expected["net"]
        assert net["currency"] == "EUR"
        average = run("average-net-booking-value-non-cancelled")
        assert Decimal(average["value"]) == expected["average"].quantize(Decimal("0.0001"))
        ancillary = run("ancillary-service-transaction-amount")
        assert Decimal(ancillary["value"]) == expected["ancillary"]


def test_grouped_temporal_filters_and_drilldown():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        total = next(item for item in metrics if item["slug"] == "total-booking-records")
        status_dim = next(item for item in total["compatible_dimensions"] if item["slug"] == "booking-status")
        date_prop = next(item for item in total["compatible_date_properties"] if item["slug"] == "booking-date")
        grouped = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={"metric_id": total["id"], "group_by_property_ids": [status_dim["id"]]},
        ).json()
        assert grouped["status"] == "ok"
        by_key = {item["key"]: item for item in grouped["series"]}
        assert by_key["cancelled"]["matching_row_count"] == 10
        assert sum(item["matching_row_count"] for item in grouped["series"]) == 40
        filtered = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={
                "metric_id": total["id"],
                "filters": [{"property_id": status_dim["id"], "operator": "eq", "value": "cancelled"}],
            },
        ).json()
        assert filtered["value"] == "10"
        net = next(item for item in metrics if item["slug"] == "net-booking-value-non-cancelled")
        cancelled_on_net = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={
                "metric_id": net["id"],
                "filters": [{"property_id": status_dim["id"], "operator": "eq", "value": "cancelled"}],
            },
        ).json()
        assert cancelled_on_net["status"] in {"empty", "ok"}
        assert cancelled_on_net["matching_row_count"] == 0
        series = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={
                "metric_id": total["id"],
                "date_property_id": date_prop["id"],
                "time_granularity": "month",
            },
        ).json()
        assert series["status"] == "ok"
        assert series["series"]
        drill = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/drilldown",
            json={
                "metric_id": total["id"],
                "group_by_property_ids": [status_dim["id"]],
                "group_key": "cancelled",
            },
        ).json()
        assert drill["matching_row_count"] == 10
        assert drill["total_rows"] == 10
        assert all(row["booking_status"] == "cancelled" for row in drill["rows"])
        typed = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/query",
            json={
                "metric_id": total["id"],
                "date_property_id": date_prop["id"],
                "date_from": "2025-03-02",
                "date_to": "2025-03-05",
            },
        ).json()
        assert typed["status"] == "ok"
        assert int(typed["value"]) == 4


def test_invalid_and_unavailable_states():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        retail_metrics = client.get(f"/api/v1/workspaces/{retail['id']}/intelligence/metrics").json()["metrics"]
        revenue = next(item for item in retail_metrics if item["slug"] == "recorded-net-revenue")
        assert revenue["definition_status"] == "definition_only"
        executed = client.post(
            f"/api/v1/workspaces/{retail['id']}/intelligence/query",
            json={"metric_id": revenue["id"]},
        ).json()
        assert executed["status"] == "incomplete_definition"
        txn = next(item for item in retail_metrics if item["slug"] == "transaction-count")
        txn_result = client.post(
            f"/api/v1/workspaces/{retail['id']}/intelligence/query",
            json={"metric_id": txn["id"]},
        ).json()
        assert txn_result["status"] in {"provider_unavailable", "missing_dataset", "unverified_mapping"}
        horizon_metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        leak = client.post(
            f"/api/v1/workspaces/{retail['id']}/intelligence/query",
            json={"metric_id": horizon_metrics[0]["id"]},
        ).json()
        assert leak["status"] == "invalid_metric"
        overview = client.get(f"/api/v1/workspaces/{retail['id']}/intelligence/overview").json()
        assert all(item["status"] != "ok" or item.get("metric_slug") == "transaction-count" for item in overview["kpis"])
        assert not any(item["status"] == "ok" for item in overview["kpis"])


def test_saved_views_revision_pin_and_authorization(monkeypatch):
    from sqlalchemy import select

    from app.db.models import IdentityRecord, MembershipRecord
    from app.db.session import session_scope

    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        total = next(item for item in metrics if item["slug"] == "total-booking-records")
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/views",
            json={
                "name": "Cancelled mix",
                "metric_id": total["id"],
                "chart_type": "bar",
                "query": {
                    "metric_id": total["id"],
                    "group_by_property_ids": [total["compatible_dimensions"][0]["id"]],
                },
            },
        )
        assert created.status_code == 201
        view = created.json()
        assert view["uses_current_revision"] is True
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/views").json()["views"]
        assert any(item["id"] == view["id"] for item in listed)
        leak = client.get(f"/api/v1/workspaces/{retail['id']}/intelligence/views/{view['id']}")
        assert leak.status_code == 404
        client.post(f"/api/v1/workspaces/{horizon['id']}/ontology/publish", json={"notes": "later"})
        again = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/views/{view['id']}").json()
        assert again["uses_current_revision"] is False
        adopted = client.patch(
            f"/api/v1/workspaces/{horizon['id']}/intelligence/views/{view['id']}",
            json={"adopt_current_revision": True},
        ).json()
        assert adopted["uses_current_revision"] is True
        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-local") is None:
                session.add(IdentityRecord(id="viewer-local", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-local"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=horizon["id"], identity_id="viewer-local", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-local")
        blocked = client.delete(f"/api/v1/workspaces/{horizon['id']}/intelligence/views/{view['id']}")
        assert blocked.status_code == 403
        readable = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/views")
        assert readable.status_code == 200
