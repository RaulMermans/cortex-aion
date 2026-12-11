#!/usr/bin/env python3
"""Idempotent development workspace seed."""
from app.bootstrap import bootstrap_application
from app.config import load_settings


def main() -> None:
    settings = load_settings()
    bootstrap_application(settings)
    print("workspace seed complete")


if __name__ == "__main__":
    main()
