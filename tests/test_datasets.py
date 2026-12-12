from __future__ import annotations

import io
import json

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _retail(client: TestClient) -> dict:
    return client.get("/api/v1/workspaces/slug/retailsur").json()


def _horizon(client: TestClient) -> dict:
    return client.get("/api/v1/workspaces/slug/horizon-hospitality").json()


def _csv_bytes(text: str = "id,name\nA-01,alpha\nA-02,beta\n") -> bytes:
    return text.encode("utf-8")


def test_seed_registers_retailsur_descriptors_without_claiming_connection():
    with TestClient(app) as client:
        retail = _retail(client)
        catalog = client.get(f"/api/v1/workspaces/{retail['id']}/datasets").json()
        slugs = {item["slug"] for item in catalog["datasets"]}
        assert "ventas-2026-10" in slugs
        assert "productos" in slugs
        assert "tiendas" in slugs
        assert "clientes-crm" in slugs
        assert "clientes-erp" in slugs
        assert "correspondencia-clientes" in slugs
        ventas = next(item for item in catalog["datasets"] if item["slug"] == "ventas-2026-10")
        assert ventas["availability"] == "registered_not_connected"
        assert ventas["provenance_kind"] == "historical_documented"
        assert ventas["row_count"] is None
        preview = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{ventas['id']}/preview",
            json={"page": 1, "page_size": 10},
        )
        assert preview.status_code == 409
        assert preview.json()["detail"]["code"] == "provider_unavailable"
        profile = client.get(f"/api/v1/workspaces/{retail['id']}/datasets/{ventas['id']}/profile")
        assert profile.status_code == 200
        assert profile.json()["status"] == "unavailable"
        assert profile.json()["row_count"] is None


def test_horizon_synthetic_datasets_are_available():
    with TestClient(app) as client:
        horizon = _horizon(client)
        catalog = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()
        slugs = {item["slug"] for item in catalog["datasets"]}
        assert slugs >= {"guests", "properties", "bookings", "services", "service-transactions", "quality-issues"}
        guests = next(item for item in catalog["datasets"] if item["slug"] == "guests")
        assert guests["availability"] == "available"
        assert guests["provenance_kind"] == "synthetic_demo"
        assert guests["row_count"] == 24
        schema = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}/schema").json()
        names = [col["name"] for col in schema["columns"]]
        assert names == ["guest_id", "guest_segment", "country", "registration_date"]
        preview = client.post(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}/preview",
            json={"page": 1, "page_size": 10, "search": "G-0001"},
        )
        assert preview.status_code == 200
        assert preview.json()["total_rows"] == 1
        assert preview.json()["rows"][0]["guest_id"] == "G-0001"


def test_csv_json_parquet_import_and_duplicate_slug():
    with TestClient(app) as client:
        retail = _retail(client)
        csv_file = ("sample.csv", _csv_bytes(), "text/csv")
        imported = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={
                "name": "Sample CSV",
                "slug": "sample-csv",
                "data_policy_acknowledged": "true",
                "classification": "internal",
            },
            files={"file": csv_file},
        )
        assert imported.status_code == 201
        body = imported.json()
        assert body["row_count"] == 2
        assert body["availability"] == "available"
        json_payload = json.dumps([{"sku": "00012", "qty": 2}, {"sku": "00013", "qty": 3}]).encode()
        json_import = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Sample JSON", "slug": "sample-json", "data_policy_acknowledged": "true"},
            files={"file": ("sample.json", json_payload, "application/json")},
        )
        assert json_import.status_code == 201
        schema = client.get(
            f"/api/v1/workspaces/{retail['id']}/datasets/{json_import.json()['id']}/schema"
        ).json()
        sku = next(col for col in schema["columns"] if col["name"] == "sku")
        assert sku["inferred_type"] == "string"
        table = pa.table({"code": ["H-1", "H-2"], "amount": [1.5, 2.5]})
        buffer = io.BytesIO()
        pq.write_table(table, buffer)
        parquet_import = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Sample Parquet", "slug": "sample-parquet", "data_policy_acknowledged": "true"},
            files={"file": ("sample.parquet", buffer.getvalue(), "application/octet-stream")},
        )
        assert parquet_import.status_code == 201
        duplicate = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Copy", "slug": "sample-csv", "data_policy_acknowledged": "true"},
            files={"file": csv_file},
        )
        assert duplicate.status_code == 409
        patched = client.patch(
            f"/api/v1/workspaces/{retail['id']}/datasets/{body['id']}",
            json={"description": "Updated"},
        )
        assert patched.json()["description"] == "Updated"


def test_archive_restore_and_restart_persistence(tmp_path, monkeypatch):
    db = tmp_path / "persist.sqlite"
    storage = tmp_path / "persist-files"
    monkeypatch.setenv("CORTEX_DATABASE_URL", f"sqlite:///{db}")
    monkeypatch.setenv("CORTEX_DATA_STORAGE_PATH", str(storage))
    with TestClient(app) as client:
        retail = _retail(client)
        created = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Durable", "slug": "durable", "data_policy_acknowledged": "true"},
            files={"file": ("durable.csv", _csv_bytes(), "text/csv")},
        ).json()
        dataset_id = created["id"]
        archived = client.post(f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}/archive")
        assert archived.json()["status"] == "archived"
        listed = client.get(f"/api/v1/workspaces/{retail['id']}/datasets").json()["datasets"]
        assert "durable" not in {item["slug"] for item in listed}
        restored = client.post(f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}/restore")
        assert restored.json()["status"] == "active"
    with TestClient(app) as client:
        retail = _retail(client)
        fetched = client.get(f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}")
        assert fetched.status_code == 200
        assert fetched.json()["slug"] == "durable"
        preview = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}/preview",
            json={"page": 1, "page_size": 10},
        )
        assert preview.json()["total_rows"] == 2


def test_seed_is_idempotent_for_datasets():
    with TestClient(app) as client:
        horizon = _horizon(client)
        first = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()
        guests = next(item for item in first["datasets"] if item["slug"] == "guests")
        client.patch(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}",
            json={"description": "User note"},
        )
    with TestClient(app) as client:
        horizon = _horizon(client)
        second = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()
        guests = next(item for item in second["datasets"] if item["slug"] == "guests")
        assert guests["description"] == "User note"
        assert len([item for item in second["datasets"] if item["slug"] == "guests"]) == 1


def test_malformed_and_nested_uploads_fail():
    with TestClient(app) as client:
        retail = _retail(client)
        nested = json.dumps([{"id": "1", "meta": {"city": "Madrid"}}]).encode()
        response = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Nested", "slug": "nested", "data_policy_acknowledged": "true"},
            files={"file": ("nested.json", nested, "application/json")},
        )
        assert response.status_code == 422
        empty = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Empty", "slug": "empty", "data_policy_acknowledged": "true"},
            files={"file": ("empty.csv", b"id,name\n", "text/csv")},
        )
        assert empty.status_code == 422
        policy = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "NoAck", "slug": "no-ack", "data_policy_acknowledged": "false"},
            files={"file": ("ok.csv", _csv_bytes(), "text/csv")},
        )
        assert policy.status_code == 422
        assert policy.json()["detail"]["code"] == "policy_acknowledgement_required"


def test_versions_are_immutable_and_comparable():
    with TestClient(app) as client:
        retail = _retail(client)
        first = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Versioned", "slug": "versioned", "data_policy_acknowledged": "true"},
            files={"file": ("v1.csv", b"id,value\n1,10\n2,20\n", "text/csv")},
        ).json()
        dataset_id = first["id"]
        v1 = first["current_version_id"]
        second = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}/versions",
            data={"data_policy_acknowledged": "true"},
            files={"file": ("v2.csv", b"id,value,extra\n1,10,x\n2,20,y\n3,30,z\n", "text/csv")},
        )
        assert second.status_code == 201
        v2 = second.json()["id"]
        assert second.json()["version_number"] == 2
        current = client.get(f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}").json()
        assert current["current_version_id"] == v2
        preview_v1 = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}/preview",
            json={"version_id": v1, "page": 1, "page_size": 10},
        )
        assert preview_v1.json()["total_rows"] == 2
        diff = client.get(
            f"/api/v1/workspaces/{retail['id']}/datasets/{dataset_id}/versions/compare",
            params={"left": v1, "right": v2},
        )
        assert diff.json()["added"] == ["extra"]
        assert diff.json()["removed"] == []


def test_external_reference_rejects_secrets_and_urls():
    with TestClient(app) as client:
        retail = _retail(client)
        forbidden = client.post(
            f"/api/v1/workspaces/{retail['id']}/sources",
            json={
                "name": "Bad lake",
                "source_type": "azure_data_lake",
                "provider_kind": "external_reference",
                "external": {
                    "kind": "azure_data_lake",
                    "logical_name": "x",
                    "relative_path": "https://example.blob.core.windows.net/container/file?sig=abc",
                },
            },
        )
        assert forbidden.status_code == 422
        created = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets",
            json={
                "name": "Databricks bookings",
                "slug": "databricks-bookings",
                "format": "unknown",
                "data_policy_acknowledged": True,
                "source": {
                    "name": "gold.bookings",
                    "source_type": "azure_databricks",
                    "provider_kind": "external_reference",
                    "external": {
                        "kind": "azure_databricks",
                        "catalog": "main",
                        "schema": "horizon",
                        "table": "bookings",
                        "provider_configuration_ref": "foundry-unverified",
                    },
                },
            },
        )
        assert created.status_code == 201
        body = created.json()
        assert body["availability"] == "registered_not_connected"
        preview = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{body['id']}/preview",
            json={},
        )
        assert preview.status_code == 409


def test_module_registry_marks_data_hub_implemented():
    with TestClient(app) as client:
        retail = _retail(client)
        hub = next(item for item in retail["modules"] if item["id"] == "data.hub")
        assert hub["implementation_status"] == "implemented"
        assert hub["availability"] == "enabled"
        ontology = next(item for item in retail["modules"] if item["id"] == "data.ontology")
        assert ontology["implementation_status"] == "implemented"
        assert ontology["availability"] == "enabled"
        horizon = _horizon(client)
        hub_h = next(item for item in horizon["modules"] if item["id"] == "data.hub")
        assert hub_h["availability"] == "enabled"
        ont_h = next(item for item in horizon["modules"] if item["id"] == "data.ontology")
        assert ont_h["availability"] == "enabled"
        pipelines = next(item for item in retail["modules"] if item["id"] == "data.pipelines")
        quality = next(item for item in retail["modules"] if item["id"] == "data.quality")
        assert pipelines["implementation_status"] == "implemented"
        assert quality["availability"] == "enabled"
        h_pipe = next(item for item in horizon["modules"] if item["id"] == "data.pipelines")
        assert h_pipe["availability"] == "enabled"


def test_openapi_includes_dataset_routes():
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert "/api/v1/workspaces/{workspace_id}/datasets" in paths
        assert "/api/v1/workspaces/{workspace_id}/datasets/import" in paths
        assert "/api/v1/workspaces/{workspace_id}/datasets/{dataset_id}/preview" in paths
        assert "/api/v1/workspaces/{workspace_id}/ontology" in paths
        assert "/api/v1/workspaces/{workspace_id}/ontology/graph" in paths
        assert RETAILSUR_SLUG and HORIZON_SLUG


def test_parquet_metadata_enforces_row_limit(monkeypatch):
    from app.config import load_settings
    from app.datasets.errors import UploadLimitError
    from app.datasets.ingestion import ingest_parquet

    monkeypatch.setenv("CORTEX_MAX_TABULAR_ROWS", "3")
    settings = load_settings()
    table = pa.table({"code": ["a", "b", "c", "d"], "amount": [1, 2, 3, 4]})
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    try:
        ingest_parquet(buffer.getvalue(), settings)
        raise AssertionError("oversized parquet should be rejected")
    except UploadLimitError as exc:
        assert "Row count" in str(exc)
