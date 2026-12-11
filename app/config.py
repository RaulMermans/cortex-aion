"""Process configuration. Invalid modes fail explicitly; there is no live→demo fallback."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional

APP_VERSION = "0.5.0"
ALLOWED_MODES = ("demo", "azure")
ALLOWED_AUTH = ("cli", "managed_identity")
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = REPO_ROOT / "data" / "cortex.sqlite"
DEFAULT_IDENTITY_ID = "dev-local-owner"
DEFAULT_IDENTITY_NAME = "Local developer"


@dataclass(frozen=True)
class Settings:
    mode: str
    environment: str
    auth: str
    storage_account: Optional[str]
    silver_path: Optional[str]
    quarantine_path: Optional[str]
    log_level: str
    database_url: str
    local_identity_id: str
    local_identity_name: str
    seed_on_startup: bool
    version: str = APP_VERSION

    @property
    def azure_configured(self) -> bool:
        return (
            self.mode == "azure"
            and bool(self.storage_account)
            and bool(self.silver_path)
            and bool(self.quarantine_path)
        )


def sqlite_url_for_path(path: Path) -> str:
    resolved = path if path.is_absolute() else (REPO_ROOT / path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{resolved.as_posix()}"


def resolve_database_url() -> str:
    explicit = os.getenv("CORTEX_DATABASE_URL")
    if explicit:
        if explicit.startswith("sqlite:///") and not explicit.startswith("sqlite:////"):
            raw = explicit.removeprefix("sqlite:///")
            if raw not in {":memory:"} and not raw.startswith("/"):
                return sqlite_url_for_path(Path(raw))
        return explicit
    path_value = os.getenv("CORTEX_DB_PATH")
    path = Path(path_value) if path_value else DEFAULT_DB_PATH
    return sqlite_url_for_path(path)


def load_settings() -> Settings:
    mode = os.getenv("CORTEX_MODE", "demo")
    if mode not in ALLOWED_MODES:
        raise ValueError("CORTEX_MODE must be demo or azure")
    auth = os.getenv("CORTEX_AUTH", "cli")
    if auth not in ALLOWED_AUTH:
        raise ValueError("Unsupported authentication mode")
    seed_raw = os.getenv("CORTEX_SEED_ON_STARTUP", "1").strip().lower()
    return Settings(
        mode=mode,
        environment=os.getenv("CORTEX_ENV", "local"),
        auth=auth,
        storage_account=os.getenv("CORTEX_STORAGE_ACCOUNT") or None,
        silver_path=os.getenv("CORTEX_SILVER_PATH") or None,
        quarantine_path=os.getenv("CORTEX_QUARANTINE_PATH") or None,
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        database_url=resolve_database_url(),
        local_identity_id=os.getenv("CORTEX_LOCAL_IDENTITY_ID", DEFAULT_IDENTITY_ID),
        local_identity_name=os.getenv("CORTEX_LOCAL_IDENTITY_NAME", DEFAULT_IDENTITY_NAME),
        seed_on_startup=seed_raw not in {"0", "false", "no"},
    )
