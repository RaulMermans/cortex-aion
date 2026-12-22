from __future__ import annotations

import pytest

from app import limits
from app.intelligence import reuse


@pytest.fixture(autouse=True)
def isolated_application_database(tmp_path, monkeypatch):
    limits._active.clear()
    limits._started.clear()
    reuse.clear()
    monkeypatch.setenv("CORTEX_DATABASE_URL", f"sqlite:///{tmp_path / 'cortex-test.sqlite'}")
    monkeypatch.setenv("CORTEX_DATA_STORAGE_PATH", str(tmp_path / "dataset-files"))
    monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_ID", "dev-local-owner")
    monkeypatch.setenv("CORTEX_LOCAL_IDENTITY_NAME", "Local developer")
    monkeypatch.setenv("CORTEX_SEED_ON_STARTUP", "1")
    if "CORTEX_MODE" not in __import__("os").environ:
        monkeypatch.setenv("CORTEX_MODE", "demo")
