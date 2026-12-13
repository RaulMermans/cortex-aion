"""Opt-in connection to an existing Foundry prompt agent; no provisioning or fallback."""
from __future__ import annotations

from contextlib import contextmanager
from urllib.parse import urlsplit

from app.config import Settings
from app.providers.agent import AgentProvider, AgentTurnOutcome, AgentTurnRequest, UnavailableFoundryProvider
from app.schemas import AgentAvailability, AgentMessage


def configured(settings: Settings) -> bool:
    endpoint = urlsplit(settings.foundry_project_endpoint or "")
    host = endpoint.hostname or ""
    return bool(
        settings.foundry_enabled
        and settings.foundry_agent_name
        and endpoint.scheme == "https"
        and host.endswith(".services.ai.azure.com")
        and not endpoint.username and not endpoint.password and not endpoint.query and not endpoint.fragment
        and endpoint.path.startswith("/api/projects/")
        and len(endpoint.path.rstrip("/").split("/")) == 4
    )


class FoundryAgentProvider(AgentProvider):
    """Foundry owns the agent definition, model, and native conversation runtime."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def availability(self) -> AgentAvailability:
        # Configuration is not proof of connectivity. A real turn verifies invocation.
        return AgentAvailability(
            available=False,
            reason="configured_unverified",
            detail="Foundry invocation is enabled; successful execution must be verified by a real turn.",
        )

    @contextmanager
    def _client(self):
        from azure.ai.projects import AIProjectClient
        from azure.identity import AzureCliCredential, ManagedIdentityCredential

        credential = AzureCliCredential() if self.settings.auth == "cli" else ManagedIdentityCredential()
        with credential, AIProjectClient(
            endpoint=self.settings.foundry_project_endpoint,
            credential=credential,
            allow_preview=True,
        ) as project:
            # Agent-scoped client uses the named agent endpoint. SDK documents
            # preview opt-in for this client constructor, even for prompt agents.
            with project.get_openai_client(
                agent_name=self.settings.foundry_agent_name, timeout=30.0, max_retries=0,
            ) as client:
                yield client

    def send(self, message: AgentMessage) -> None:
        raise NotImplementedError("Use the conversation-scoped execute_turn contract.")

    def execute_turn(self, request: AgentTurnRequest) -> AgentTurnOutcome:
        # Initial handshake intentionally sends only the user's message. Workspace data
        # and business tools require a separately reviewed, explicitly authorized bridge.
        reference = request.external_conversation_ref
        try:
            with self._client() as client:
                if not reference:
                    reference = client.conversations.create().id
                response = client.responses.create(
                    conversation=reference,
                    input=request.user_message,
                    max_output_tokens=512,
                )
                if any(item.type == "function_call" for item in response.output):
                    return AgentTurnOutcome(
                        status="failed", error_code="foundry_tools_not_connected",
                        error_detail="Foundry requested a tool. Business tool transport is not enabled yet.",
                        external_conversation_ref=reference,
                    )
                if response.status != "completed" or not response.output_text:
                    return AgentTurnOutcome(
                        status="failed", error_code="foundry_incomplete_response",
                        error_detail="Foundry did not return a completed text response.",
                        external_conversation_ref=reference,
                    )
                return AgentTurnOutcome(
                    status="completed", assistant_content=response.output_text,
                    external_conversation_ref=reference,
                )
        except Exception as exc:
            # Do not log provider payloads, tokens, endpoints or user content.
            status_code = getattr(exc, "status_code", None)
            code = {
                401: "foundry_authentication_failed",
                403: "foundry_authorization_failed",
                404: "foundry_resource_not_found",
                429: "foundry_rate_limited",
            }.get(status_code, "foundry_invocation_failed")
            return AgentTurnOutcome(
                status="failed", error_code=code,
                error_detail="Foundry invocation failed. Verify configuration, identity, quota and agent status.",
                external_conversation_ref=reference,
            )


def resolve_foundry_runtime(settings: Settings) -> AgentProvider:
    if configured(settings):
        return FoundryAgentProvider(settings)
    return UnavailableFoundryProvider()
