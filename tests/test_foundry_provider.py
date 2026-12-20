from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

from app.config import load_settings
from app.providers.agent import AgentTurnRequest, UnavailableFoundryProvider
from app.providers.foundry import FoundryAgentProvider, resolve_foundry_runtime


def settings(**overrides):
    base = replace(
        load_settings(),
        foundry_enabled=True,
        foundry_project_endpoint="https://example.services.ai.azure.com/api/projects/demo",
        foundry_agent_name="example-agent",
    )
    return replace(base, **overrides) if overrides else base


def _client(provider, monkeypatch, client):
    @contextmanager
    def fake_client():
        yield client

    monkeypatch.setattr(provider, "_client", fake_client)


def test_opt_in_and_endpoint_validation():
    assert isinstance(resolve_foundry_runtime(replace(settings(), foundry_enabled=False)), UnavailableFoundryProvider)
    assert isinstance(resolve_foundry_runtime(replace(settings(), foundry_project_endpoint="https://example.org/api/projects/demo")), UnavailableFoundryProvider)
    assert isinstance(resolve_foundry_runtime(settings()), FoundryAgentProvider)


def test_native_conversation_and_no_context_leak(monkeypatch):
    provider = FoundryAgentProvider(settings())
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    client.responses.create.return_value = SimpleNamespace(status="completed", output=[], output_text="Hello", id="resp_1")
    _client(provider, monkeypatch, client)
    first = provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Hello", context={"actor_identity": "private"}))
    assert first.status == "completed"
    assert first.external_conversation_ref == "conv_demo"
    client.responses.create.assert_called_once()
    kwargs = client.responses.create.call_args.kwargs
    assert kwargs["conversation"] == "conv_demo"
    assert kwargs["input"] == "Hello"
    assert "actor_identity" not in str(kwargs["input"])
    provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Again", external_conversation_ref="conv_demo"))
    client.conversations.create.assert_called_once()


def test_function_call_continuation_correlates_call_id(monkeypatch):
    provider = FoundryAgentProvider(settings(foundry_tools_enabled=True, foundry_inline_tools=True))
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    function_item = SimpleNamespace(type="function_call", name="query_metric", call_id="call_abc", arguments='{"metric_id":"m1"}')
    first = SimpleNamespace(status="incomplete", output=[function_item], output_text="", id="resp_1")
    second = SimpleNamespace(status="completed", output=[], output_text="There are 40 bookings [cite:ev_ok_1].", id="resp_2")
    client.responses.create.side_effect = [first, second]
    _client(provider, monkeypatch, client)
    executed = []

    def execute_tool(name, arguments):
        executed.append((name, arguments))
        return {"status": "ok", "data": {"value": "40"}, "cite_as": ["ev_ok_1"]}

    result = provider.execute_turn(
        AgentTurnRequest(conversation_id="local", user_message="How many bookings?", context={"control": {"workspace": "horizon"}}),
        execute_tool=execute_tool,
    )
    assert result.status == "completed"
    assert executed == [("query_metric", {"metric_id": "m1"})]
    initial = client.responses.create.call_args_list[0].kwargs
    assert initial["conversation"] == "conv_demo"
    assert "tools" not in initial  # named agents reject request-level tools
    assert initial["input"][0]["type"] == "message"
    assert initial["input"][0]["role"] == "developer"
    assert initial["input"][0]["content"][0]["type"] == "input_text"
    assert "horizon" in initial["input"][0]["content"][0]["text"]
    assert initial["input"][1] == {
        "type": "message",
        "role": "user",
        "content": [{"type": "input_text", "text": "How many bookings?"}],
    }
    continuation = client.responses.create.call_args_list[1].kwargs
    assert continuation["conversation"] == "conv_demo"
    assert "previous_response_id" not in continuation
    assert "tools" not in continuation
    assert continuation["input"][0]["call_id"] == "call_abc"
    assert continuation["input"][0]["type"] == "function_call_output"
    assert "40" in continuation["input"][0]["output"]
    assert any(item["event_type"] == "foundry_continuation" for item in result.events)


def test_failure_never_fabricates_or_falls_back(monkeypatch):
    provider = FoundryAgentProvider(settings())
    client = Mock()
    client.responses.create.side_effect = RuntimeError("private diagnostic")
    _client(provider, monkeypatch, client)
    result = provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Hello", external_conversation_ref="conv_demo"))
    assert result.status == "failed"
    assert result.assistant_content is None
    assert "private diagnostic" not in result.error_detail


def test_malformed_call_and_budget_limits(monkeypatch):
    provider = FoundryAgentProvider(settings(foundry_tools_enabled=True, agent_max_tool_calls=1, agent_max_continuation_rounds=2))
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    bad = SimpleNamespace(type="function_call", name="query_metric", call_id="c1", arguments="not-json")
    extra = SimpleNamespace(type="function_call", name="query_metric", call_id="c2", arguments='{"metric_id":"m1"}')
    client.responses.create.return_value = SimpleNamespace(status="incomplete", output=[bad, extra], output_text="", id="resp_1")
    _client(provider, monkeypatch, client)
    result = provider.execute_turn(
        AgentTurnRequest(conversation_id="local", user_message="Query"),
        execute_tool=lambda name, arguments: {"status": "ok"},
    )
    assert result.status == "failed"
    assert result.error_code == "foundry_tool_budget_exceeded"
    assert result.assistant_content is None


def test_context_budget_and_toolset_authorization(monkeypatch):
    provider = FoundryAgentProvider(settings(foundry_tools_enabled=True, foundry_inline_tools=True))
    oversized = provider._bounded_context({"untrusted": {"notes": "n" * 50_000}, "semantic": {"relevant_metric_definitions": list(range(500))}})
    assert len(oversized.encode("utf-8")) <= 8192
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    item = SimpleNamespace(type="function_call", name="search_entities", call_id="c1", arguments='{"query":"x"}')
    client.responses.create.side_effect = [
        SimpleNamespace(status="incomplete", output=[item], output_text="", id="resp_1"),
        SimpleNamespace(status="completed", output=[], output_text="Limited toolset.", id="resp_2"),
    ]
    _client(provider, monkeypatch, client)
    called = []
    result = provider.execute_turn(
        AgentTurnRequest(conversation_id="local", user_message="Search"),
        execute_tool=lambda name, arguments: called.append(name) or {"status": "ok"},
    )
    assert called == []
    assert any(event.get("event_type") == "tool_authorization_denied" for event in result.events)
    assert result.status == "completed"


def test_tools_remain_disabled_without_opt_in(monkeypatch):
    provider = FoundryAgentProvider(settings(foundry_tools_enabled=False))
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    item = SimpleNamespace(type="function_call", name="query_metric", call_id="c1", arguments="{}")
    client.responses.create.return_value = SimpleNamespace(status="incomplete", output=[item], output_text="", id="resp_1")
    _client(provider, monkeypatch, client)
    result = provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Query"), execute_tool=lambda *_: {"status": "ok"})
    assert result.error_code == "foundry_tools_not_connected"
