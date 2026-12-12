#!/usr/bin/env python3
"""Apply Alembic migrations to the configured application database."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402
from app.db.migrate import upgrade_head  # noqa: E402


def main() -> None:
    settings = load_settings()
    upgrade_head(settings.database_url)
    print(f"migrations applied: {settings.database_url}")


if __name__ == "__main__":
    main()
