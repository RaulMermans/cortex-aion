"""Microsoft Foundry integration contract. Sprint 01: explicit unavailability only."""
from __future__ import annotations

from app.schemas import AgentAvailability, AgentMessage


class AgentNotConfigured(RuntimeError):
    """Live or simulated agent execution is not enabled."""


class AgentProvider:
    def availability(self) -> AgentAvailability:
        raise NotImplementedError

    def send(self, message: AgentMessage) -> None:
        raise NotImplementedError


class UnavailableFoundryProvider(AgentProvider):
    """Production agent runtime is Microsoft Foundry. This app does not simulate chat in Sprint 01."""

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
