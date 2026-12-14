"""Operator-invoked live Foundry evaluation. Not run by CI. Bounded, paid calls."""
from __future__ import annotations

from app.config import load_settings
from app.providers.agent import AgentTurnRequest
from app.providers.foundry import configured, resolve_foundry_runtime


PROMPTS = (
    "How many booking records do we have?",
    "Can we treat the October financial results as complete?",
)


def main() -> int:
    settings = load_settings()
    if not configured(settings):
        print("Foundry is not configured.")
        return 2
    if not settings.foundry_tools_enabled:
        print("Set CORTEX_FOUNDRY_TOOLS_ENABLED=1 after registering portal tools. Refusing unbounded live eval.")
        return 2
    provider = resolve_foundry_runtime(settings)
    for prompt in PROMPTS:
        outcome = provider.execute_turn(AgentTurnRequest(conversation_id="foundry-eval", user_message=prompt))
        print(f"{prompt!r} -> {outcome.status} {outcome.error_code or ''}")
        if outcome.assistant_content:
            print(outcome.assistant_content[:400])
        if outcome.status != "completed":
            return 1
    print("Live prompts completed. Confirm values against Intelligence and Investigations in the application.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
