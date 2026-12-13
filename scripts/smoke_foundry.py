"""Explicit live smoke check of the existing Foundry provider (not run by CI)."""
from app.config import load_settings
from app.providers.agent import AgentTurnRequest
from app.providers.foundry import configured, resolve_foundry_runtime


def main() -> int:
    settings = load_settings()
    if not configured(settings):
        print("Foundry is not configured. Set the opt-in flag, project endpoint and agent name.")
        return 2
    outcome = resolve_foundry_runtime(settings).execute_turn(
        AgentTurnRequest(conversation_id="foundry-smoke", user_message="Introduce yourself in one short sentence.")
    )
    if outcome.status != "completed" or not outcome.assistant_content:
        print(f"Foundry smoke failed: {outcome.error_code or outcome.status}")
        return 1
    print("Foundry provider invocation succeeded.")
    print(outcome.assistant_content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
