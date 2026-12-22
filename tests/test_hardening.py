"""Sprint 12A: one consolidated scenario per critical risk."""
from __future__ import annotations

import io
import json
import logging
import os
import shutil
import tarfile
import urllib.error
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select, text

from app import backup, limits
from app.config import load_settings
from app.db.migrate import IncompatibleSchema, current_revision, head_revision, upgrade
from app.db.models import AgentTurnRecord, IdentityRecord, MembershipRecord, OperatorBindingRecord
from app.db.session import session_scope
from app.integrations.adapters import azure
from app.integrations.adapters.base import AdapterContext
from app.integrations.errors import ComputeUnavailable, normalize_provider_error
from app.main import app
from app.observability import JsonFormatter
from app.persistence import UnsafePersistence, check_persistence
from app.providers.agent import AgentTurnOutcome
from app.providers.foundry import FoundryAgentProvider
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG

FOUNDRY = {
    "CORTEX_FOUNDRY_ENABLED": "1",
    "FOUNDRY_PROJECT_ENDPOINT": "https://example.services.ai.azure.com/api/projects/demo",
    "FOUNDRY_AGENT_NAME": "example-agent",
}


def _ws(client: TestClient, slug: str) -> str:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()["id"]


@pytest.fixture(params=["sqlite", "postgresql"])
def second_database(request, tmp_path):
    """An empty database. PostgreSQL runs only where CORTEX_TEST_POSTGRES_URL is set, as in CI."""
    if request.param == "sqlite":
        yield f"sqlite:///{tmp_path / 'second.sqlite'}"
        return
    admin_url = os.getenv("CORTEX_TEST_POSTGRES_URL")
    if not admin_url:
        pytest.skip("CORTEX_TEST_POSTGRES_URL is not set")
    name = f"cortex_{uuid4().hex}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    yield admin.url.set(database=name).render_as_string(hide_password=False)
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    admin.dispose()


def test_unsafe_configuration_and_untrusted_writes_are_rejected(monkeypatch):
    def rejected(match: str, **env: str) -> None:
        with monkeypatch.context() as patch:
            for key, value in env.items():
                patch.setenv(key, value)
            with pytest.raises(ValueError, match=match) as error:
                load_settings()
            assert "s3cret" not in str(error.value)

    # An unknown environment name counts as deployed.
    rejected("CORTEX_AGENT_HARNESS", CORTEX_ENV="prdo", CORTEX_AGENT_HARNESS="1")
    rejected("managed_identity", CORTEX_ENV="container", CORTEX_AUTH="cli", **FOUNDRY)
    rejected("sslmode", CORTEX_ENV="container", CORTEX_DATABASE_URL="postgresql://u:s3cret@db/x")
    rejected("PostgreSQL", CORTEX_REQUIRE_DURABLE_STATE="1")
    rejected("trusted operator binding", CORTEX_LIVE_INTEGRATIONS="1")
    rejected("must not exceed", CORTEX_AGENT_MAX_TOOL_CALLS="1000")

    monkeypatch.setattr("app.persistence.mount_of", lambda path: ("/mnt", "cifs"))
    with pytest.raises(UnsafePersistence, match="network filesystem"):
        check_persistence(load_settings())
    monkeypatch.undo()
    monkeypatch.setenv("CORTEX_MODE", "demo")

    with TestClient(app) as client:
        body = {"name": "Forged", "slug": "forged", "industry": "x"}
        forged = client.post("/api/v1/workspaces", json=body, headers={"Origin": "https://evil.example"})
        assert forged.status_code == 403
        assert "forged" not in client.get("/api/v1/workspaces").text
        # Identity headers carry no authority at the API.
        spoofed = client.get("/api/v1/identity", headers={"X-MS-CLIENT-PRINCIPAL-ID": "intruder"})
        assert "intruder" not in spoofed.text


def test_resources_cannot_be_reached_from_another_workspace_or_role(monkeypatch):
    with TestClient(app) as client:
        horizon, retail = _ws(client, HORIZON_SLUG), _ws(client, RETAILSUR_SLUG)
        own, other = f"/api/v1/workspaces/{horizon}", f"/api/v1/workspaces/{retail}"
        dataset = client.get(f"{own}/datasets").json()["datasets"][0]["id"]
        investigation = client.get(f"{own}/investigations").json()["investigations"][0]["id"]
        connection = client.get(f"{own}/connections").json()["connections"][0]["id"]
        conversation = client.post(f"{own}/agent/conversations", json={"title": "Private"}).json()["id"]
        paths = [
            f"datasets/{dataset}",
            f"datasets/{dataset}/schema",
            f"investigations/{investigation}",
            f"connections/{connection}",
            f"agent/conversations/{conversation}",
        ]
        for path in paths:
            assert client.get(f"{own}/{path}").status_code == 200, path
            assert client.get(f"{other}/{path}").status_code == 404, path

        with session_scope() as session:
            session.add(IdentityRecord(id="viewer", display_name="Viewer"))
            session.add(IdentityRecord(id="outsider", display_name="Outsider"))
            session.flush()
            session.add(MembershipRecord(workspace_id=horizon, identity_id="viewer", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer")
        assert client.get(f"{own}/{paths[0]}").status_code == 200
        assert client.get(f"{own}/{paths[4]}").status_code == 404  # conversations are private to their owner
        assert client.patch(f"{own}/connections/{connection}", json={"enabled": False}).status_code == 403
        assert client.post(f"{own}/datasets/{dataset}/archive").status_code == 403
        assert client.get(f"{other}/intelligence/live-gold").status_code in {403, 404}
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "outsider")
        for path in paths:
            assert client.get(f"{own}/{path}").status_code in {403, 404}, path


def test_existing_state_survives_migration_restart_and_reseed(monkeypatch, second_database, tmp_path):
    monkeypatch.setenv("CORTEX_DATABASE_URL", second_database)
    url = load_settings().database_url
    # A populated database from the previous release, with the conflicts migration 0013 must resolve.
    upgrade(url, "0012_workspace_customization")
    engine = create_engine(url)
    stamp = "2026-12-01T00:00:00+00:00"

    def add(connection, table: str, **values) -> None:
        names = ", ".join(values)
        marks = ", ".join(f":{name}" for name in values)
        connection.execute(text(f"INSERT INTO {table} ({names}) VALUES ({marks})"), values)

    with engine.begin() as connection:
        add(connection, "identities", id="dev-local-owner", display_name="Owner", created_at=stamp)
        add(connection, "workspaces", id="w1", slug="mine", name="Mine", industry="x", kind="user", status="active",
            icon="box", accent_color="#000000", configuration_version=1, configuration_json="{}", created_at=stamp, updated_at=stamp)
        add(connection, "agent_conversations", id="c1", workspace_id="w1", owner_identity="dev-local-owner",
            title="Kept", provider_mode="foundry", created_at=stamp, updated_at=stamp)
        add(connection, "agent_conversation_messages", id="m1", workspace_id="w1", conversation_id="c1", role="user",
            content="Hi", delivery_status="stored", citations_json="[]", created_at=stamp)
        for turn, status in (("t1", "completed"), ("t2", "processing"), ("t3", "processing")):
            add(connection, "agent_turns", id=turn, workspace_id="w1", conversation_id="c1", status=status, idempotency_key="same",
                provider_mode="foundry", user_message_id="m1", context_snapshot_json="{}", evidence_json="[]", started_at=stamp)
    with TestClient(app) as client:
        assert current_revision(engine) == head_revision()
        with engine.connect() as connection:
            turns = dict(connection.execute(text("SELECT id, status FROM agent_turns")).all())
        assert turns == {"t1": "completed", "t2": "failed", "t3": "failed"}
        horizon = _ws(client, HORIZON_SLUG)
        client.patch(f"/api/v1/workspaces/{horizon}", json={"name": "Renamed by user"})
    with TestClient(app) as client:
        assert client.get(f"/api/v1/workspaces/{horizon}").json()["name"] == "Renamed by user"
        ready = client.get("/api/v1/health/ready").json()
        assert ready["status"] == "ready" and ready["database"]["status"] == "ok"

    # Rolling back only the image must not run old code on a newer schema.
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '9999_future'"))
    with pytest.raises(IncompatibleSchema), TestClient(app):
        pass
    engine.dispose()


def test_backup_restores_state_and_files_and_never_overwrites(monkeypatch, second_database, tmp_path):
    archive = tmp_path / "state.tgz"
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        base = f"/api/v1/workspaces/{horizon}"
        uploaded = client.post(
            f"{base}/datasets/import",
            files={"file": ("rows.csv", b"id,name\n1,alpha\n2,beta\n", "text/csv")},
            data={"name": "Backed up", "data_policy_acknowledged": "true"},
        ).json()
        client.post(f"{base}/agent/conversations", json={"title": "Remember me"})
        with session_scope() as session:
            session.scalars(select(OperatorBindingRecord)).first().config_json = {"account": "private-account"}
        created = backup.create(load_settings(), archive)
    assert archive.stat().st_mode & 0o077 == 0
    with tarfile.open(archive) as content:
        assert b"private-account" not in content.extractfile("tables/operator_bindings.jsonl").read()
    with pytest.raises(backup.BackupError, match="already contains data"):
        backup.restore(load_settings(), archive)

    monkeypatch.setenv("CORTEX_DATABASE_URL", second_database)
    monkeypatch.setenv("CORTEX_DATA_STORAGE_PATH", str(tmp_path / "restored-files"))
    # A damaged archive is refused before anything is written.
    damaged = tmp_path / "damaged.tgz"
    with tarfile.open(archive) as source, tarfile.open(damaged, "w:gz") as target:
        for member in source:
            body = source.extractfile(member).read()
            body = body.replace(b"alpha", b"omega")
            target.addfile(member, io.BytesIO(body))
    with pytest.raises(backup.BackupError, match="Checksum"):
        backup.restore(load_settings(), damaged)
    assert current_revision(create_engine(load_settings().database_url)) is None

    assert backup.restore(load_settings(), archive) == created == backup.verify(archive)
    with TestClient(app) as client:
        preview = client.post(f"{base}/datasets/{uploaded['id']}/preview", json={}).json()
        assert [row["name"] for row in preview["rows"]] == ["alpha", "beta"]
        titles = [item["title"] for item in client.get(f"{base}/agent/conversations").json()["conversations"]]
        assert "Remember me" in titles


def test_provider_failures_are_recorded_bounded_and_never_replaced(monkeypatch):
    for key, value in FOUNDRY.items():
        monkeypatch.setenv(key, value)
    calls: list[str | None] = []

    def timeout(self, request, execute_tool=None, emit_event=None):
        calls.append(request.external_conversation_ref)
        return AgentTurnOutcome(status="failed", error_code="foundry_timeout", error_detail="No answer in time.")

    monkeypatch.setattr(FoundryAgentProvider, "execute_turn", timeout)
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        base = f"/api/v1/workspaces/{horizon}"
        conversation = client.post(f"{base}/agent/conversations", json={"title": "x"}).json()["id"]
        turns = f"{base}/agent/conversations/{conversation}/turns"
        body = {"content": "Hello", "idempotency_key": "resend-1"}
        first, again = client.post(turns, json=body).json(), client.post(turns, json=body).json()
        assert first["status"] == "failed" and first["error_code"] == "foundry_timeout"
        assert again["id"] == first["id"] and len(calls) == 1  # a resend is not billed twice
        messages = client.get(f"{base}/agent/conversations/{conversation}").json()["messages"]
        assert [item["role"] for item in messages] == ["user"]
        # Everything else keeps working while Foundry is down.
        assert client.get(f"{base}/intelligence/metrics").status_code == 200
        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 200 and "last_foundry_turn_failed" in ready.json()["degraded"]

        # Lost dataset storage is reported, and heals when it returns.
        storage = load_settings().data_storage_path
        dataset = next(item for item in client.get(f"{base}/datasets").json()["datasets"] if item["availability"] == "available")
        storage.rename(storage.with_name("offline"))
        gone = client.post(f"{base}/datasets/{dataset['id']}/preview", json={})
        assert gone.status_code >= 400
        shutil.rmtree(storage)  # recreated empty by the failed read
        storage.with_name("offline").rename(storage)
        assert client.post(f"{base}/datasets/{dataset['id']}/preview", json={}).status_code == 200

        # Removing an operator binding revokes the connections that use it.
        connection = next(item for item in client.get(f"{base}/connections").json()["connections"] if item["provider_type"] == "synthetic")
        with session_scope() as session:
            session.get(OperatorBindingRecord, connection["binding_id"]).capabilities_json = []
        monkeypatch.setattr("app.integrations.service.sync_operator_bindings", lambda *args: None)
        assert client.get(f"{base}/connections/{connection['id']}/assets").status_code >= 400

    # Live adapters: one retry for reads, none for statements, and a stopped warehouse stays stopped.
    monkeypatch.setattr(azure, "_entra_token", lambda context, scope: "token")
    monkeypatch.setattr(azure.time, "sleep", lambda seconds: None)
    requests: list[str] = []

    def failing(request, timeout):
        requests.append(request.get_method())
        raise urllib.error.HTTPError(request.full_url, 503, "https://internal.example/tenant", {}, None)

    monkeypatch.setattr(azure._opener, "open", failing)
    context = AdapterContext(
        workspace_id="w", connection_id="c", provider_type="databricks_sql", capabilities=["semantic_query"],
        max_duration_ms=15_000, max_result_bytes=65_536, max_rows=100, live_enabled=True, allow_compute=True,
        authorized_resources=["main.gold.sales"], binding_config={"host": "h", "warehouse_id": "1"},
    )
    for method, attempts in (("GET", 2), ("POST", 1)):
        requests.clear()
        with pytest.raises(urllib.error.HTTPError) as error:
            azure._http_json(context, method, "https://h/x", "token", None)
        assert len(requests) == attempts
    assert "internal" not in normalize_provider_error(error.value).message

    monkeypatch.setattr(azure, "_databricks_get", lambda context, path: {"state": "STOPPED"})
    monkeypatch.setattr(azure, "_databricks_post", lambda *args: pytest.fail("a statement would start the warehouse"))
    spec = azure.SemanticQuerySpec(aggregation="count")
    with pytest.raises(ComputeUnavailable):
        azure.DatabricksSqlAdapter().semantic_query(context, "main.gold.sales", spec)


def test_consumption_is_bounded_and_logs_hold_no_sensitive_values(monkeypatch):
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    monkeypatch.setattr(logging.getLogger(), "handlers", [handler])
    for key, value in {**FOUNDRY, "CORTEX_AGENT_MAX_TURNS_PER_DAY": "1", "CORTEX_EXPENSIVE_CONCURRENCY": "1"}.items():
        monkeypatch.setenv(key, value)

    def crash(self, request, execute_tool=None, emit_event=None):
        raise RuntimeError("Bearer s3cret-token for customer 4711")

    monkeypatch.setattr(FoundryAgentProvider, "execute_turn", crash)
    with TestClient(app, raise_server_exceptions=False) as client:
        horizon = _ws(client, HORIZON_SLUG)
        base = f"/api/v1/workspaces/{horizon}"
        conversation = client.post(f"{base}/agent/conversations", json={"title": "x"}).json()["id"]
        turns = f"{base}/agent/conversations/{conversation}/turns"
        headers = {"Authorization": "Bearer s3cret-token"}
        crashed = client.post(turns, json={"content": "private question"}, headers=headers)
        assert crashed.json()["error_code"] == "turn_interrupted" and "s3cret" not in crashed.text
        assert client.post(turns, json={"content": "again"}).status_code == 429
        with session_scope() as session:
            assert session.scalar(select(func.count()).select_from(AgentTurnRecord).where(AgentTurnRecord.conversation_id == conversation)) == 1

        upload = {"files": {"file": ("a.csv", b"id\n1\n", "text/csv")}, "data": {"name": "Small", "data_policy_acknowledged": "true"}}
        with limits.expensive("upload", load_settings()):
            assert client.post(f"{base}/datasets/import", **upload).status_code == 429
        assert client.post(f"{base}/datasets/import", **upload).status_code == 201
        assert client.post(f"{base}/datasets/import", **{**upload, "data": {"name": "A"}}).status_code == 422
        assert client.post("/api/v1/workspaces", content=b"x" * (3 * 1024 * 1024)).status_code == 413
        undeclared = (b"x" * 1024 * 1024 for _ in range(3))  # chunked, so no Content-Length to check
        assert client.post("/api/v1/workspaces", content=undeclared).status_code == 413
        client.get(f"{base}/datasets?token=s3cret-token")

    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    output = json.dumps(lines)
    assert "s3cret" not in output and "private question" not in output and "4711" not in output
    request = next(item for item in lines if item["event"] == "request" and item.get("route", "").endswith("/turns"))
    assert {"request_id", "status", "duration_ms", "workspace_id"} <= request.keys()
