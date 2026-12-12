from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import IdentityRecord, MembershipRecord
from app.db.session import session_scope
from app.main import app


def _csv() -> bytes:
    return b"id,name\n1,a\n2,b\n"


def test_cross_workspace_dataset_access_is_rejected():
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        guests = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "guests"
        )
        leaked = client.get(f"/api/v1/workspaces/{retail['id']}/datasets/{guests['id']}")
        assert leaked.status_code == 404
        preview = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/{guests['id']}/preview",
            json={},
        )
        assert preview.status_code == 404
        source = client.get(f"/api/v1/workspaces/{horizon['id']}/sources").json()["sources"][0]
        stolen = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets",
            json={
                "name": "Stolen",
                "slug": "stolen",
                "source_id": source["id"],
                "data_policy_acknowledged": True,
                "format": "unknown",
            },
        )
        assert stolen.status_code in {404, 422}


def test_viewer_cannot_mutate_datasets(monkeypatch):
    with TestClient(app) as client:
        retail = client.get("/api/v1/workspaces/slug/retailsur").json()
        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-local") is None:
                session.add(IdentityRecord(id="viewer-local", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-local"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=retail["id"], identity_id="viewer-local", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-local")
        readable = client.get(f"/api/v1/workspaces/{retail['id']}/datasets")
        assert readable.status_code == 200
        denied = client.post(
            f"/api/v1/workspaces/{retail['id']}/datasets/import",
            data={"name": "Nope", "slug": "nope", "data_policy_acknowledged": "true"},
            files={"file": ("x.csv", _csv(), "text/csv")},
        )
        assert denied.status_code == 403


def test_archived_workspace_cannot_import():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            json={"name": "Temp Data", "slug": "temp-data", "industry": "general", "template": "blank"},
        ).json()
        client.patch(
            f"/api/v1/workspaces/{created['id']}/configuration",
            json={"enabled_modules": ["overview", "data.hub", "settings"]},
        )
        client.post(f"/api/v1/workspaces/{created['id']}/archive")
        denied = client.post(
            f"/api/v1/workspaces/{created['id']}/datasets/import",
            data={"name": "Nope", "slug": "nope", "data_policy_acknowledged": "true"},
            files={"file": ("x.csv", _csv(), "text/csv")},
        )
        assert denied.status_code == 409


def test_path_traversal_and_oversized_upload(tmp_path, monkeypatch):
    monkeypatch.setenv("CORTEX_MAX_UPLOAD_BYTES", "64")
    monkeypatch.setenv("CORTEX_DATA_STORAGE_PATH", str(tmp_path / "files"))
    from app.config import load_settings as reload_settings
    from app.datasets.ingestion import ingest_payload
    from app.datasets.errors import StorageError, UploadLimitError
    from app.datasets.storage import LocalDatasetStorage

    settings = reload_settings()
    try:
        ingest_payload(b"id,name\n" + b"x" * 200, settings=settings, filename="huge.csv")
        assert False, "expected size rejection"
    except UploadLimitError:
        pass
    storage = LocalDatasetStorage(settings)
    try:
        storage.resolve("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "../etc/passwd")
        assert False, "traversal should fail"
    except StorageError:
        pass
    try:
        storage.resolve("not-a-uuid", "also-not")
        assert False
    except StorageError:
        pass


def test_invalid_filter_rejected():
    with TestClient(app) as client:
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        guests = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "guests"
        )
        response = client.post(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}/preview",
            json={"filters": [{"column": "guest_id", "operator": "gt", "value": "1"}]},
        )
        assert response.status_code == 422
        missing_col = client.post(
            f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}/preview",
            json={"filters": [{"column": "not_a_column", "operator": "eq", "value": "x"}]},
        )
        assert missing_col.status_code == 422


def test_storage_reference_is_opaque():
    with TestClient(app) as client:
        horizon = client.get("/api/v1/workspaces/slug/horizon-hospitality").json()
        guests = next(
            item
            for item in client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
            if item["slug"] == "guests"
        )
        detail = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets/{guests['id']}").json()
        ref = detail["current_version"]["storage_reference"]
        assert ref.startswith("local://")
        assert "/tmp" not in ref
        assert "dataset-files" not in ref
