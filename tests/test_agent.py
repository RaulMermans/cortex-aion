from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.workspaces.models import HORIZON_SLUG, RETAILSUR_SLUG


def _ws(client: TestClient, slug: str) -> dict:
    return client.get(f"/api/v1/workspaces/slug/{slug}").json()


def test_conversation_persistence_and_ownership(monkeypatch):
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations",
            json={"title": "Booking review"},
        )
        assert created.status_code == 201
        conversation = created.json()
        assert conversation["owner_identity"] == "dev-local-owner"
        turn = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}/turns",
            json={"content": "What are the main business metrics?", "active_module": "overview"},
        )
        assert turn.status_code == 201
        payload = turn.json()
        assert payload["status"] == "unavailable"
        assert payload["error_code"] == "foundry_not_configured"
        assert not any(event["event_type"] == "assistant_response_received" for event in payload["events"])
        detail = client.get(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}"
        ).json()
        assert len(detail["messages"]) == 1
        assert detail["messages"][0]["role"] == "user"
        assert all(item["role"] != "assistant" for item in detail["messages"])
        duplicate = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}/turns",
            json={
                "content": "Retry",
                "idempotency_key": "turn-1",
            },
        )
        again = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}/turns",
            json={"content": "Retry", "idempotency_key": "turn-1"},
        )
        assert duplicate.status_code == 201
        assert again.status_code == 201
        assert again.json()["id"] == duplicate.json()["id"]
        retail = _ws(client, RETAILSUR_SLUG)
        leaked = client.get(f"/api/v1/workspaces/{retail['id']}/agent/conversations/{conversation['id']}")
        assert leaked.status_code == 404
        from app.db.models import IdentityRecord, MembershipRecord
        from app.db.session import session_scope

        with session_scope() as session:
            if session.get(IdentityRecord, "viewer-agent") is None:
                session.add(IdentityRecord(id="viewer-agent", display_name="Viewer"))
            existing = session.scalar(select(MembershipRecord).where(MembershipRecord.identity_id == "viewer-agent"))
            if existing is None:
                session.add(MembershipRecord(workspace_id=horizon["id"], identity_id="viewer-agent", role="viewer"))
        monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "viewer-agent")
        hidden = client.get(f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}")
        assert hidden.status_code == 404
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/agent/conversations").json()["conversations"]
        assert listed == []


def test_context_assembly_bounds_and_isolation():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        metric = next(item for item in metrics if item["slug"] == "total-booking-records")
        resolved = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/context/resolve",
            json={
                "active_module": "intelligence",
                "resource": {
                    "resource_type": "metric",
                    "metric_id": metric["id"],
                    "ontology_revision_id": metric["ontology_revision_id"],
                },
            },
        )
        assert resolved.status_code == 200
        body = resolved.json()
        assert body["semantic"]["published_ontology_revision"] == metric["ontology_revision_id"]
        assert body["resource"]["selected_resource_reference"] == metric["id"]
        assert body["control"]["foundry_connected"] is False
        stolen = client.post(
            f"/api/v1/workspaces/{retail['id']}/agent/context/resolve",
            json={
                "active_module": "intelligence",
                "resource": {"resource_type": "metric", "metric_id": metric["id"]},
            },
        )
        assert stolen.status_code == 200
        assert stolen.json()["resource"]["limitations"]
        assert stolen.json()["resource"]["selected_resource_reference"] in {None, metric["id"]}
        assert "not available" in " ".join(stolen.json()["resource"]["limitations"]).lower() or stolen.json()[
            "resource"
        ]["relevant_evidence"] == []
        retail_inv = client.get(f"/api/v1/workspaces/{retail['id']}/investigations").json()["investigations"]
        coverage = next(item for item in retail_inv if "coverage" in item["title"].lower())
        investigation_ctx = client.post(
            f"/api/v1/workspaces/{retail['id']}/agent/context/resolve",
            json={
                "active_module": "investigations",
                "resource": {"resource_type": "investigation", "investigation_id": coverage["id"]},
            },
        ).json()
        assert investigation_ctx["freshness"]["investigation_evidence"] == "captured"
        native = client.get(f"/api/v1/workspaces/{retail['id']}/investigations/{coverage['id']}/context").json()
        assert native["evidence_truncated"] is False or native["additional_evidence_path"]
        assert native["evidence_included_count"] <= native["evidence_total_count"]


def test_business_tools_use_existing_services():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        retail = _ws(client, RETAILSUR_SLUG)
        metrics = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "list_business_metrics", "arguments": {}},
        )
        assert metrics.status_code == 200
        booking = next(item for item in metrics.json()["data"]["metrics"] if item["slug"] == "total-booking-records")
        queried = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "query_metric", "arguments": {"metric_id": booking["id"]}},
        ).json()
        assert queried["status"] == "ok"
        assert queried["data"]["value"] == "40"
        assert queried["evidence_references"]
        guests = next(item for item in metrics.json()["data"]["metrics"] if item["slug"] == "unique-guests-with-bookings")
        guest_value = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "query_metric", "arguments": {"metric_id": guests["id"]}},
        ).json()["data"]["value"]
        assert guest_value == "24"
        net = next(item for item in metrics.json()["data"]["metrics"] if item["slug"] == "net-booking-value-non-cancelled")
        net_result = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "query_metric", "arguments": {"metric_id": net["id"]}},
        ).json()
        assert Decimal(net_result["data"]["value"]) == Decimal("7885.00")
        search = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "search_entities", "arguments": {"query": "guest"}},
        )
        assert search.status_code == 200
        quality = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "get_data_quality", "arguments": {}},
        )
        assert quality.status_code == 200
        retail_metrics = client.post(
            f"/api/v1/workspaces/{retail['id']}/agent/tools/execute",
            json={"tool_name": "list_business_metrics", "arguments": {}},
        ).json()["data"]["metrics"]
        unavailable = next(item for item in retail_metrics if item["status"] != "available")
        retail_query = client.post(
            f"/api/v1/workspaces/{retail['id']}/agent/tools/execute",
            json={"tool_name": "query_metric", "arguments": {"metric_id": unavailable["id"]}},
        ).json()
        assert retail_query["data"]["status"] in {"incomplete_definition", "provider_unavailable", "unavailable", "missing_dataset", "unpublished"}
        assert retail_query["data"].get("value") not in {"40", 40}
        investigations = client.get(f"/api/v1/workspaces/{retail['id']}/investigations").json()["investigations"]
        coverage = next(item for item in investigations if "coverage" in item["title"].lower())
        inv = client.post(
            f"/api/v1/workspaces/{retail['id']}/agent/tools/execute",
            json={"tool_name": "get_investigation_context", "arguments": {"investigation_id": coverage["id"]}},
        )
        assert inv.status_code == 200
        assert inv.json()["data"]["investigation_id"] == coverage["id"]
        foreign = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "get_investigation_context", "arguments": {"investigation_id": coverage["id"]}},
        )
        assert foreign.status_code in {404, 422}


def test_provider_lifecycle_rejects_unknown_tools_and_harness_fallback(monkeypatch):
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        unknown = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "run_sql", "arguments": {}},
        )
        assert unknown.status_code == 404
        conversation = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations",
            json={"title": "Harness blocked"},
        ).json()
        blocked = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}/turns",
            json={"content": "Run demo", "harness_scenario": "horizon_metric"},
        )
        assert blocked.status_code == 409
        status = client.get(f"/api/v1/workspaces/{horizon['id']}/agent/status").json()
        assert status["foundry_connected"] is False
        assert status["harness_enabled"] is False
        assert status["provider"]["reason"] == "not_configured"
        monkeypatch.setenv("CORTEX_AGENT_HARNESS", "1")
        enabled = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations",
            json={"title": "Harness demo"},
        ).json()
        demo = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{enabled['id']}/turns",
            json={"content": "Demonstrate metric tool", "harness_scenario": "horizon_metric"},
        )
        assert demo.status_code == 201
        body = demo.json()
        assert body["status"] == "completed"
        assert body["demonstration"] is True
        assert any(event["event_type"] == "tool_execution_completed" for event in body["events"])
        assert any(event["event_type"] == "evidence_retrieved" for event in body["events"])
        messages = client.get(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{enabled['id']}/messages"
        ).json()["messages"]
        assert any(item["demonstration"] and "INTEGRATION DEMONSTRATION" in item["content"] for item in messages)


def test_sprint08_evidence_identity_revision_and_truncation():
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        created = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations",
            json={"title": "Contextual metric integrity", "business_question": "Which metric was selected?"},
        ).json()
        guests = client.get(f"/api/v1/workspaces/{horizon['id']}/entities").json()["entities"]
        guest = next(item for item in guests if item["slug"] == "guest")
        records = client.post(
            f"/api/v1/workspaces/{horizon['id']}/entities/{guest['id']}/records/query",
            json={"page": 1, "page_size": 5},
        ).json()
        record = records["records"][0]
        detail = client.get(
            f"/api/v1/workspaces/{horizon['id']}/entities/{guest['id']}/records/{record['record_identity']}"
        ).json()
        missing = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
            json={
                "kind": "contextual_metric",
                "entity_type_id": guest["id"],
                "record_identity": record["record_identity"],
                "resource_id": "not-a-real-metric",
                "ontology_revision_id": detail["record"]["ontology_revision_id"],
            },
        )
        assert missing.status_code == 422
        assert "not available" in missing.json()["detail"]["message"].lower() or "metric" in missing.json()["detail"]["message"].lower()
        if detail["contextual_metrics"]:
            metric = detail["contextual_metrics"][0]
            attached = client.post(
                f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
                json={
                    "kind": "contextual_metric",
                    "entity_type_id": guest["id"],
                    "record_identity": record["record_identity"],
                    "resource_id": metric["metric_id"],
                    "ontology_revision_id": detail["record"]["ontology_revision_id"],
                },
            )
            assert attached.status_code == 201
            assert attached.json()["snapshot"]["metric_id"] == metric["metric_id"]
            assert attached.json()["snapshot"]["metric_name"] == metric["name"]
        if detail["relationships"]:
            relationship = detail["relationships"][0]
            related = client.post(
                f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
                json={
                    "kind": "related_records",
                    "entity_type_id": guest["id"],
                    "record_identity": record["record_identity"],
                    "relationship_id": relationship["relationship_id"],
                    "relationship_direction": relationship["direction"],
                    "ontology_revision_id": detail["record"]["ontology_revision_id"],
                },
            )
            assert related.status_code == 201
            assert related.json()["ontology_revision_id"] == detail["record"]["ontology_revision_id"]
            snapshot = related.json()["snapshot"]
            if snapshot.get("truncated"):
                assert snapshot.get("original_count") is not None
                assert snapshot.get("sample_vs_complete") == "sampled"
        grouped = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        total = next(item for item in grouped if item["slug"] == "total-booking-records")
        status_dim = next(item for item in total["compatible_dimensions"] if item["slug"] == "booking-status")
        series_evidence = client.post(
            f"/api/v1/workspaces/{horizon['id']}/investigations/{created['id']}/evidence",
            json={
                "kind": "analytical_grouped",
                "query": {
                    "metric_id": total["id"],
                    "ontology_revision_id": total["ontology_revision_id"],
                    "group_by_property_ids": [status_dim["id"]],
                },
            },
        )
        assert series_evidence.status_code == 201
        series_snapshot = series_evidence.json()["snapshot"]
        if series_snapshot.get("truncated"):
            assert "truncation_explanation" in series_snapshot
            assert series_snapshot.get("original_count") is not None


def test_configured_foundry_turn_persists_response(monkeypatch):
    from app.providers.agent import AgentTurnOutcome
    from app.providers.foundry import FoundryAgentProvider

    monkeypatch.setenv("CORTEX_FOUNDRY_ENABLED", "1")
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.services.ai.azure.com/api/projects/demo")
    monkeypatch.setenv("FOUNDRY_AGENT_NAME", "example-agent")
    calls = []

    def fake_turn(self, request, execute_tool=None, emit_event=None):
        calls.append(request)
        return AgentTurnOutcome(status="completed", assistant_content="Provider response", external_conversation_ref="conv_demo")

    monkeypatch.setattr(FoundryAgentProvider, "execute_turn", fake_turn)
    with TestClient(app) as client:
        workspace = _ws(client, HORIZON_SLUG)
        path = f"/api/v1/workspaces/{workspace['id']}/agent"
        conversation = client.post(f"{path}/conversations", json={"title": "Live bridge"}).json()
        turn_path = f"{path}/conversations/{conversation['id']}/turns"
        first = client.post(turn_path, json={"content": "Hello"}).json()
        assert first["status"] == "completed"
        assert first["provider_mode"] == "foundry"
        assert not first["demonstration"]
        second = client.post(turn_path, json={"content": "Again"}).json()
        assert second["status"] == "completed"
        assert calls[1].external_conversation_ref == "conv_demo"
        detail = client.get(f"{path}/conversations/{conversation['id']}").json()
        assert detail["messages"][-1]["content"] == "Provider response"
        assert client.get(f"{path}/status").json()["foundry_connected"] is True


def test_foundry_tools_authorized_context_and_citations(monkeypatch):
    from app.providers.foundry import FoundryAgentProvider

    monkeypatch.setenv("CORTEX_FOUNDRY_ENABLED", "1")
    monkeypatch.setenv("CORTEX_FOUNDRY_TOOLS_ENABLED", "1")
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.services.ai.azure.com/api/projects/demo")
    monkeypatch.setenv("FOUNDRY_AGENT_NAME", "example-agent")

    def fake_turn(self, request, execute_tool=None, emit_event=None):
        assert request.context["workspace"]["workspace_slug"] == "horizon-hospitality"
        assert request.context["control"]["actor_identity"]
        result = execute_tool("query_metric", {"metric_id": request.context["resource"]["selected_resource_reference"]})
        cite = result["cite_as"][0]
        return __import__("app.providers.agent", fromlist=["AgentTurnOutcome"]).AgentTurnOutcome(
            status="completed",
            assistant_content=f"Bookings total {result['data']['value']} [cite:{cite}, invented]",
            events=[{"event_type": "function_requested", "status": "ok", "tool_name": "query_metric", "metadata": {}}],
            external_conversation_ref="conv_tools",
        )

    monkeypatch.setattr(FoundryAgentProvider, "execute_turn", fake_turn)
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        metrics = client.get(f"/api/v1/workspaces/{horizon['id']}/intelligence/metrics").json()["metrics"]
        metric = next(item for item in metrics if item["slug"] == "total-booking-records")
        conversation = client.post(f"/api/v1/workspaces/{horizon['id']}/agent/conversations", json={"title": "Tools"}).json()
        turn = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}/turns",
            json={
                "content": "How many booking records do we have?",
                "active_module": "intelligence",
                "resource": {"resource_type": "metric", "metric_id": metric["id"]},
            },
        ).json()
        assert turn["status"] == "completed"
        assert any(event["event_type"] == "tool_execution_completed" for event in turn["events"])
        assert turn["evidence_references"]
        detail = client.get(f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}").json()
        assistant = detail["messages"][-1]
        hub = client.get(f"/api/v1/workspaces/{horizon['id']}/integrations/hub").json()["providers"]
        assert next(item for item in hub if item["provider_type"] == "foundry")["verified_connectivity"] == "operational"
        assert "invented" not in assistant["content"]
        assert assistant["citations"]
        assert all(item["verified"] for item in assistant["citations"])
        retail = _ws(client, RETAILSUR_SLUG)
        stolen = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "get_investigation_context", "arguments": {"investigation_id": "other-workspace"}},
        )
        assert stolen.status_code in {404, 422}


def test_preflight_security_harness_pagination_and_version_integrity(monkeypatch):
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        listed = client.get(f"/api/v1/workspaces/{horizon['id']}/agent/conversations?limit=1").json()
        assert "conversations" in listed
        assert listed["limit"] == 1
        datasets = client.get(f"/api/v1/workspaces/{horizon['id']}/datasets").json()["datasets"]
        dataset = datasets[0]
        missing_version = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "inspect_dataset", "arguments": {"dataset_id": dataset["id"], "version_id": "missing-version"}},
        ).json()
        assert missing_version["status"] == "rejected"
        assert missing_version["data"] == {}
        huge = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "search_entities", "arguments": {"query": "x" * 20_000}},
        )
        assert huge.status_code == 422
    monkeypatch.setenv("CORTEX_ENV", "container")
    monkeypatch.setenv("CORTEX_AGENT_HARNESS", "1")
    with pytest.raises(ValueError, match="CORTEX_AGENT_HARNESS"), TestClient(app):
        pass
    monkeypatch.delenv("CORTEX_AGENT_HARNESS")
    with TestClient(app) as client:
        horizon = _ws(client, HORIZON_SLUG)
        status = client.get(f"/api/v1/workspaces/{horizon['id']}/agent/status").json()
        assert status["harness_enabled"] is False
        blocked_tool = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/tools/execute",
            json={"tool_name": "list_business_metrics", "arguments": {}},
        )
        assert blocked_tool.status_code == 403
        conversation = client.post(f"/api/v1/workspaces/{horizon['id']}/agent/conversations", json={"title": "Prod"}).json()
        harness = client.post(
            f"/api/v1/workspaces/{horizon['id']}/agent/conversations/{conversation['id']}/turns",
            json={"content": "demo", "harness_scenario": "horizon_metric"},
        )
        assert harness.status_code == 409
