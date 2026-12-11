#!/usr/bin/env python3
"""Apply Alembic migrations to the configured application database."""
from app.config import load_settings
from app.db.migrate import upgrade_head


def main() -> None:
    settings = load_settings()
    upgrade_head(settings.database_url)
    print(f"migrations applied: {settings.database_url}")


if __name__ == "__main__":
    main()
