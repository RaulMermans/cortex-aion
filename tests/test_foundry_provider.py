from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

from app.config import load_settings
from app.providers.agent import AgentTurnRequest, UnavailableFoundryProvider
from app.providers.foundry import FoundryAgentProvider, resolve_foundry_runtime


def settings():
    return replace(load_settings(), foundry_enabled=True,
                   foundry_project_endpoint="https://example.services.ai.azure.com/api/projects/demo",
                   foundry_agent_name="example-agent")


def test_opt_in_and_endpoint_validation():
    assert isinstance(resolve_foundry_runtime(replace(settings(), foundry_enabled=False)), UnavailableFoundryProvider)
    assert isinstance(resolve_foundry_runtime(replace(settings(), foundry_project_endpoint="https://example.org/api/projects/demo")), UnavailableFoundryProvider)
    assert isinstance(resolve_foundry_runtime(settings()), FoundryAgentProvider)


def test_native_conversation_and_no_context_leak(monkeypatch):
    provider = FoundryAgentProvider(settings())
    client = Mock()
    client.conversations.create.return_value = SimpleNamespace(id="conv_demo")
    client.responses.create.return_value = SimpleNamespace(status="completed", output=[], output_text="Hello")

    @contextmanager
    def fake_client():
        yield client

    monkeypatch.setattr(provider, "_client", fake_client)
    first = provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Hello", context={"actor_identity": "private"}))
    assert first.status == "completed"
    assert first.external_conversation_ref == "conv_demo"
    client.responses.create.assert_called_once_with(conversation="conv_demo", input="Hello", max_output_tokens=512)
    provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Again", external_conversation_ref="conv_demo"))
    client.conversations.create.assert_called_once()


def test_failure_never_fabricates_an_answer(monkeypatch):
    provider = FoundryAgentProvider(settings())
    client = Mock()
    client.responses.create.side_effect = RuntimeError("private diagnostic")

    @contextmanager
    def fake_client():
        yield client

    monkeypatch.setattr(provider, "_client", fake_client)
    result = provider.execute_turn(AgentTurnRequest(conversation_id="local", user_message="Hello", external_conversation_ref="conv_demo"))
    assert result.status == "failed"
    assert result.assistant_content is None
    assert "private diagnostic" not in result.error_detail
