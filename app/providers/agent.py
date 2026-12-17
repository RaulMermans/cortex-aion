"""Microsoft Foundry integration contract. Sprint 09A: unavailable by default."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas import AgentAvailability, AgentMessage


class AgentNotConfigured(RuntimeError):
    """Live agent execution is not enabled."""


class AgentTurnRequest(BaseModel):
    conversation_id: str
    user_message: str
    context: dict[str, Any] = Field(default_factory=dict)
    external_conversation_ref: Optional[str] = None
    external_response_ref: Optional[str] = None


class AgentTurnOutcome(BaseModel):
    status: str
    events: list[dict[str, Any]] = Field(default_factory=list)
    assistant_content: Optional[str] = None
    error_code: Optional[str] = None
    error_detail: Optional[str] = None
    demonstration: bool = False
    external_conversation_ref: Optional[str] = None
    external_response_ref: Optional[str] = None


class AgentProvider:
    def availability(self) -> AgentAvailability:
        raise NotImplementedError

    def send(self, message: AgentMessage) -> None:
        raise NotImplementedError

    def execute_turn(self, request: AgentTurnRequest, execute_tool=None, emit_event=None) -> AgentTurnOutcome:
        raise NotImplementedError


class UnavailableFoundryProvider(AgentProvider):
    """Production agent runtime is Microsoft Foundry. This app does not simulate chat."""

    def availability(self) -> AgentAvailability:
        return AgentAvailability(
            available=False,
            reason="not_configured",
            detail=(
                "Aion Agent is owned by Microsoft Foundry. "
                "No project endpoint is configured; no local LLM or simulated conversation is running."
            ),
        )

    def send(self, message: AgentMessage) -> None:
        raise AgentNotConfigured(self.availability().detail)

    def execute_turn(self, request: AgentTurnRequest, execute_tool=None, emit_event=None) -> AgentTurnOutcome:
        availability = self.availability()
        return AgentTurnOutcome(
            status="unavailable",
            events=[
                {
                    "event_type": "provider_unavailable",
                    "status": "unavailable",
                    "metadata": {"reason": availability.reason},
                }
            ],
            error_code="foundry_not_configured",
            error_detail=availability.detail,
            demonstration=False,
            external_conversation_ref=request.external_conversation_ref,
        )
