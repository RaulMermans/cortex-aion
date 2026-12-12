from __future__ import annotations

from fastapi.testclient import TestClient

from app.datasets.inspection import inspect_records
from app.datasets.profiling import profile_records
from app.config import load_settings
from app.main import app


def test_profile_known_fixture_counts():
    with TestClient(app) as client:
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        quality = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "quality-issues"
        )
        profile = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets/{quality['id']}/profile").json()
        assert profile["status"] == "complete"
        assert profile["statistics_kind"] == "exact"
        assert profile["row_count"] == 12
        assert profile["duplicate_row_count"] == 1
        guest = next(col for col in profile["columns"] if col["column"] == "guest_id")
        assert guest["null_count"] == 1
        amount = next(col for col in profile["columns"] if col["column"] == "amount")
        assert amount["inferred_type"] == "string"


def test_identifier_leading_zeros_and_mixed_types():
    settings = load_settings()
    table = inspect_records(
        [{"id": "0001", "flag": "yes", "mixed": "1"}, {"id": "0002", "flag": "no", "mixed": "abc"}],
        settings=settings,
    )
    by_name = {col.name: col for col in table.columns}
    assert by_name["id"].inferred_type == "string"
    assert by_name["id"].potential_identifier is True
    assert by_name["flag"].inferred_type == "boolean"
    assert by_name["mixed"].inferred_type == "string"
    payload = profile_records(
        table.rows,
        [
            {
                "name": col.name,
                "inferred_type": col.inferred_type,
                "potential_identifier": col.potential_identifier,
            }
            for col in table.columns
        ],
        size_bytes=12,
        classification="internal",
        version_id="v",
    )
    ident = next(col for col in payload["columns"] if col["column"] == "id")
    assert ident["common_values_suppressed"] is True
    assert ident["distinct_count"] == 2


def test_empty_dataset_rejected_and_external_profile_unavailable():
    settings = load_settings()
    try:
        inspect_records([], settings=settings)
        assert False
    except Exception as exc:
        assert "Empty" in str(exc)
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        ventas = next(
            item
            for item in client.get(f"/api/v1/workspaces/{retail['id']}/datasets").json()["datasets"]
            if item["slug"] == "ventas-2026-10"
        )
        profile = client.get(f"/api/v1/workspaces/{retail['id']}/datasets/{ventas['id']}/profile").json()
        assert profile["statistics_kind"] == "unavailable"
        assert profile["columns"] == []


def test_profile_is_version_specific():
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        created = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Prof", "slug": "prof", "data_policy_acknowledged": "true"},
            files={"file": ("a.csv", b"id,val\n1,1\n2,2\n", "text/csv")},
        ).json()
        v1 = created["current_version_id"]
        p1 = client.get(
            f"/api/v1/workspaces/{retail['id']}/datasets/{created['id']}/profile",
            params={"version_id": v1},
        ).json()
        assert p1["row_count"] == 2
        v2 = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{created['id']}/versions",
            data={"data_policy_acknowledged": "true"},
            files={"file": ("b.csv", b"id,val\n1,1\n2,2\n3,3\n", "text/csv")},
        ).json()
        p2 = client.get(
            f"/api/v1/workspaces/{retail['id']}/datasets/{created['id']}/profile",
            params={"version_id": v2["id"]},
        ).json()
        assert p2["row_count"] == 3
        still_v1 = client.get(
            f"/api/v1/workspaces/{retail['id']}/datasets/{created['id']}/profile",
            params={"version_id": v1},
        ).json()
        assert still_v1["row_count"] == 2
