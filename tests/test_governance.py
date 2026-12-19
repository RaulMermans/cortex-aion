from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import IdentityRecord, MembershipRecord
from app.db.session import session_scope
from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def _horizon_investigation(client: TestClient, workspace_id: str) -> dict:
    items = client.get(f"/api/v1/workspaces/{workspace_id}/investigations").json()["investigations"]
    return next(item for item in items if "contract" in item["title"].lower() or "quality" in item["title"].lower())


def _create_follow_up(client: TestClient, workspace: dict, description: str) -> dict:
    investigation = _horizon_investigation(client, workspace["id"])
    created = client.post(
        f"/api/v1/workspaces/{workspace['id']}/proposals",
        json={
            "action_id": "investigation.follow_up",
            "payload": {"investigation_id": investigation["id"], "description": description},
            "justification": "Test follow-up proposal for governance lifecycle.",
            "origin": {"kind": "investigation", "investigation_id": investigation["id"]},
        },
    )
    assert created.status_code == 201, created.text
    return created.json()


def test_proposal_persistence_validation_and_lifecycle():
    with TestClient(app) as client:
        workspace = _ws(client, HORIZON_SLUG)
        created = _create_follow_up(client, workspace, "Schedule a labelled synthetic review.")
        assert created["status"] == "draft"
        assert created["origin"] == "investigation"
        assert created["revision"] == 1
        validated = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/validate")
        assert validated.status_code == 200
        assert validated.json()["validation_outcome"] == "validated_local"
        submitted = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/submit")
        assert submitted.json()["status"] == "pending_approval"
        cancelled = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/cancel")
        assert cancelled.json()["status"] == "cancelled"
        again = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/submit")
        assert again.status_code == 409


def test_policy_enforcement_deny_by_default():
    with TestClient(app) as client:
        workspace = _ws(client, HORIZON_SLUG)
        disabled = client.get(f"/api/v1/workspaces/{workspace['id']}/actions/azure.unrestricted_mutate").json()
        assert disabled["enabled"] is False
        assert disabled["policy"]["can_propose"] is False
        assert disabled["policy"]["deny_by_default"] is True
        patched = client.patch(
            f"/api/v1/workspaces/{workspace['id']}/configuration",
            json={"enabled_actions": []},
        )
        assert patched.status_code == 200
        policy = client.get(f"/api/v1/workspaces/{workspace['id']}/actions/investigation.follow_up/policy").json()
        assert policy["can_propose"] is False
        investigation = _horizon_investigation(client, workspace["id"])
        blocked = client.post(
            f"/api/v1/workspaces/{workspace['id']}/proposals",
            json={
                "action_id": "investigation.follow_up",
                "payload": {"investigation_id": investigation["id"], "description": "Should be blocked by allowlist."},
                "justification": "Workspace action allowlist is empty.",
            },
        )
        assert blocked.status_code == 201
        assert blocked.json()["status"] == "blocked"


def test_workspace_isolation_and_authorization(monkeypatch):
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        created = _create_follow_up(client, horizon, "Isolation follow-up.")
        isolated = client.get(f"/api/v1/workspaces/{retail['id']}/proposals/{created['id']}")
        assert isolated.status_code == 404
        foreign_payload = {
            "action_id": "investigation.follow_up",
            "payload": {"investigation_id": created["payload"]["investigation_id"], "description": "Cross workspace."},
            "justification": "Must not attach another workspace investigation.",
        }
        rejected = client.post(f"/api/v1/workspaces/{retail['id']}/proposals", json=foreign_payload)
        assert rejected.status_code in {201, 422}
        if rejected.status_code == 201:
            validated = client.post(f"/api/v1/workspaces/{retail['id']}/proposals/{rejected.json()['id']}/validate")
            assert validated.json()["validation_outcome"] == "blocked"
        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-gov") is None:
                session.add(IdentityRecord(id="viewer-gov", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-gov"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=horizon["id"], identity_id="viewer-gov", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-gov")
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/proposals")
        assert listed.status_code == 200
        mutate = client.post(
            f"/api/v1/workspaces/{horizon['id']}/proposals",
            json=foreign_payload,
        )
        assert mutate.status_code == 403


def test_approval_integrity_payload_and_duplicates():
    with TestClient(app) as client:
        workspace = _ws(client, HORIZON_SLUG)
        created = _create_follow_up(client, workspace, "Approve only the reviewed revision.")
        validated = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/validate").json()
        submitted = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/submit").json()
        stale = client.post(
            f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/approve",
            json={"rationale": "Stale hash", "revision": submitted["revision"], "payload_hash": "0" * 64},
        )
        assert stale.status_code == 409
        approved = client.post(
            f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/approve",
            json={
                "rationale": "Reviewed payload matches the submitted hash.",
                "revision": submitted["revision"],
                "payload_hash": submitted["payload_hash"],
            },
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "approved"
        duplicate = client.post(
            f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/approve",
            json={
                "rationale": "Second approval must fail.",
                "revision": submitted["revision"],
                "payload_hash": submitted["payload_hash"],
            },
        )
        assert duplicate.status_code == 409
        executed = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/execute")
        assert executed.status_code == 200
        assert executed.json()["execution_outcome"] == "executed"
        again = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/execute")
        assert again.status_code == 409
        assert validated["payload_hash"] == submitted["payload_hash"]


def test_dry_run_and_blocked_external_execution():
    with TestClient(app) as client:
        retail = _ws(client, RETAILSUR_SLUG)
        pipelines = client.get(f"/api/v1/workspaces/{retail['id']}/operations/pipelines").json()["pipelines"]
        adf = next(item for item in pipelines if item["provider_kind"] == "azure_data_factory")
        created = client.post(
            f"/api/v1/workspaces/{retail['id']}/proposals",
            json={
                "action_id": "pipeline.rerun_request",
                "payload": {"pipeline_id": adf["id"], "reason": "Documented historical rerun request."},
                "justification": "RetailSur has no live Data Factory connection.",
            },
        )
        assert created.status_code == 201
        body = created.json()
        assert body["status"] == "blocked"
        assert body["policy"]["can_execute"] is False
        horizon = _ws(client, HORIZON_SLUG)
        horizon_pipelines = client.get(f"/api/v1/workspaces/{horizon['id']}/operations/pipelines").json()["pipelines"]
        pipeline = horizon_pipelines[0]
        proposed = client.post(
            f"/api/v1/workspaces/{horizon['id']}/proposals",
            json={
                "action_id": "pipeline.rerun_request",
                "payload": {"pipeline_id": pipeline["id"], "reason": "Dry-run only synthetic pipeline request."},
                "justification": "Demonstrate local dry-run without Azure execution.",
            },
        )
        assert proposed.status_code == 201
        assert proposed.json()["status"] == "draft"
        validated = client.post(f"/api/v1/workspaces/{horizon['id']}/proposals/{proposed.json()['id']}/validate")
        assert validated.json()["validation_outcome"] == "external_verification_required"
        submitted = client.post(f"/api/v1/workspaces/{horizon['id']}/proposals/{proposed.json()['id']}/submit").json()
        approved = client.post(
            f"/api/v1/workspaces/{horizon['id']}/proposals/{submitted['id']}/approve",
            json={
                "rationale": "Record the request. Do not start Azure.",
                "revision": submitted["revision"],
                "payload_hash": submitted["payload_hash"],
            },
        )
        assert approved.json()["status"] == "approved"
        execute = client.post(f"/api/v1/workspaces/{horizon['id']}/proposals/{submitted['id']}/execute")
        assert execute.status_code == 409
        assert execute.json()["detail"]["code"] == "execution_blocked"


def test_governance_audit_integrity():
    with TestClient(app) as client:
        workspace = _ws(client, HORIZON_SLUG)
        created = _create_follow_up(client, workspace, "Audit trail follow-up.")
        client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/validate")
        patched = client.patch(
            f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}",
            json={"payload": {**created["payload"], "description": "Revised follow-up after validation."}},
        )
        assert patched.json()["revision"] == 2
        client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/validate")
        submitted = client.post(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/submit").json()
        client.post(
            f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/reject",
            json={
                "rationale": "Reject after revision to prove audit order.",
                "revision": submitted["revision"],
                "payload_hash": submitted["payload_hash"],
            },
        )
        events = client.get(f"/api/v1/workspaces/{workspace['id']}/proposals/{created['id']}/audit").json()["events"]
        categories = [item["category"] for item in events]
        assert "proposal_created" in categories
        assert "payload_revised" in categories
        assert "rejected" in categories
        assert not any("token" in str(item).lower() or "secret" in str(item).lower() for item in events)
        overview = client.get(f"/api/v1/workspaces/{workspace['id']}/governance/overview").json()
        assert "pending_count" in overview
        assert any(item["id"] == "investigation.follow_up" for item in overview["enabled_actions"])
