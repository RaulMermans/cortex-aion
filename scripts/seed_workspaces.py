#!/usr/bin/env python3
"""Idempotent development workspace seed."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.bootstrap import bootstrap_application  # noqa: E402
from app.config import load_settings  # noqa: E402


def main() -> None:
    settings = load_settings()
    bootstrap_application(settings)
    print("workspace seed complete")


if __name__ == "__main__":
    main()
