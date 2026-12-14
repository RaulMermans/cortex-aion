"""Print Foundry-compatible read-only tool definitions from the application registry."""
from __future__ import annotations

import json

from app.agent.foundry_tools import foundry_tool_artifact
from app.config import load_settings


def main() -> int:
    print(json.dumps(foundry_tool_artifact(load_settings()), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
