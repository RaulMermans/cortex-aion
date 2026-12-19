"""Process configuration. Invalid modes fail explicitly; there is no live→demo fallback."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional

APP_VERSION = "0.8.4"
ALLOWED_MODES = ("demo", "azure")
ALLOWED_AUTH = ("cli", "managed_identity")
PRODUCTION_LIKE_ENVIRONMENTS = frozenset({"production", "prod", "cloud", "container"})
CORE_FOUNDRY_TOOLS = (
    "get_workspace_overview",
    "list_business_metrics",
    "query_metric",
    "get_investigation_context",
    "list_investigation_evidence",
)
DEFAULT_MAX_TOOL_CALLS = 6
DEFAULT_MAX_CONTINUATION_ROUNDS = 4
DEFAULT_MAX_TURN_SECONDS = 45
DEFAULT_MAX_TOOL_RESULT_BYTES = 12_288
DEFAULT_MAX_RESPONSE_TOKENS = 700
DEFAULT_CONVERSATION_PAGE = 40
DEFAULT_MESSAGE_PAGE = 80
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = REPO_ROOT / "data" / "cortex.sqlite"
DEFAULT_DATA_STORAGE_PATH = REPO_ROOT / "data" / "dataset-files"
DEFAULT_IDENTITY_ID = "dev-local-owner"
DEFAULT_IDENTITY_NAME = "Local developer"
DEFAULT_MAX_UPLOAD_BYTES = 25 * 1024 * 1024
DEFAULT_MAX_TABULAR_ROWS = 100_000
DEFAULT_MAX_COLUMNS = 200
DEFAULT_MAX_PREVIEW_PAGE = 100
DEFAULT_MAX_CELL_LENGTH = 4_096
DEFAULT_MAX_JSON_DEPTH = 4
DEFAULT_MAX_STORAGE_BYTES = 512 * 1024 * 1024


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
    data_storage_path: Path
    local_identity_id: str
    local_identity_name: str
    seed_on_startup: bool
    max_upload_bytes: int
    max_tabular_rows: int
    max_columns: int
    max_preview_page: int
    max_cell_length: int
    max_json_depth: int
    max_storage_bytes: int
    agent_harness_enabled: bool = False
    version: str = APP_VERSION
    foundry_project_endpoint: Optional[str] = None
    foundry_agent_name: Optional[str] = None
    foundry_enabled: bool = False
    foundry_tools_enabled: bool = False
    foundry_inline_tools: bool = False
    foundry_toolset: str = "core"
    agent_max_tool_calls: int = DEFAULT_MAX_TOOL_CALLS
    agent_max_continuation_rounds: int = DEFAULT_MAX_CONTINUATION_ROUNDS
    agent_max_turn_seconds: int = DEFAULT_MAX_TURN_SECONDS
    agent_max_tool_result_bytes: int = DEFAULT_MAX_TOOL_RESULT_BYTES
    agent_max_response_tokens: int = DEFAULT_MAX_RESPONSE_TOKENS
    agent_conversation_page_size: int = DEFAULT_CONVERSATION_PAGE
    agent_message_page_size: int = DEFAULT_MESSAGE_PAGE
    live_integrations_enabled: bool = False
    databricks_host: Optional[str] = None
    databricks_http_path: Optional[str] = None
    databricks_warehouse_id: Optional[str] = None
    databricks_allowed_catalogs: tuple[str, ...] = ()
    databricks_allow_compute: bool = False
    adls_account: Optional[str] = None
    adls_allowed_containers: tuple[str, ...] = ()
    adf_subscription_id: Optional[str] = None
    adf_resource_group: Optional[str] = None
    adf_factory_name: Optional[str] = None
    retailsur_live_enabled: bool = False
    retailsur_storage_account: Optional[str] = None

    def harness_permitted(self) -> bool:
        return self.agent_harness_enabled and self.environment not in PRODUCTION_LIKE_ENVIRONMENTS

    def development_tool_endpoint_permitted(self) -> bool:
        return self.environment not in PRODUCTION_LIKE_ENVIRONMENTS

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


def resolve_data_storage_path() -> Path:
    raw = os.getenv("CORTEX_DATA_STORAGE_PATH")
    path = Path(raw) if raw else DEFAULT_DATA_STORAGE_PATH
    resolved = path if path.is_absolute() else (REPO_ROOT / path)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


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
        data_storage_path=resolve_data_storage_path(),
        local_identity_id=os.getenv("CORTEX_LOCAL_IDENTITY_ID", DEFAULT_IDENTITY_ID),
        local_identity_name=os.getenv("CORTEX_LOCAL_IDENTITY_NAME", DEFAULT_IDENTITY_NAME),
        seed_on_startup=seed_raw not in {"0", "false", "no"},
        max_upload_bytes=_int_env("CORTEX_MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES),
        max_tabular_rows=_int_env("CORTEX_MAX_TABULAR_ROWS", DEFAULT_MAX_TABULAR_ROWS),
        max_columns=_int_env("CORTEX_MAX_COLUMNS", DEFAULT_MAX_COLUMNS),
        max_preview_page=_int_env("CORTEX_MAX_PREVIEW_PAGE", DEFAULT_MAX_PREVIEW_PAGE),
        max_cell_length=_int_env("CORTEX_MAX_CELL_LENGTH", DEFAULT_MAX_CELL_LENGTH),
        max_json_depth=_int_env("CORTEX_MAX_JSON_DEPTH", DEFAULT_MAX_JSON_DEPTH),
        max_storage_bytes=_int_env("CORTEX_MAX_STORAGE_BYTES", DEFAULT_MAX_STORAGE_BYTES),
        agent_harness_enabled=os.getenv("CORTEX_AGENT_HARNESS", "").strip().lower() in {"1", "true", "yes"},
        foundry_project_endpoint=os.getenv("FOUNDRY_PROJECT_ENDPOINT") or None,
        foundry_agent_name=os.getenv("FOUNDRY_AGENT_NAME") or None,
        foundry_enabled=os.getenv("CORTEX_FOUNDRY_ENABLED", "").strip().lower() in {"1", "true", "yes"},
        foundry_tools_enabled=os.getenv("CORTEX_FOUNDRY_TOOLS_ENABLED", "").strip().lower() in {"1", "true", "yes"},
        foundry_inline_tools=os.getenv("CORTEX_FOUNDRY_INLINE_TOOLS", "").strip().lower() in {"1", "true", "yes"},
        foundry_toolset=_toolset_env(),
        agent_max_tool_calls=_int_env("CORTEX_AGENT_MAX_TOOL_CALLS", DEFAULT_MAX_TOOL_CALLS),
        agent_max_continuation_rounds=_int_env("CORTEX_AGENT_MAX_CONTINUATION_ROUNDS", DEFAULT_MAX_CONTINUATION_ROUNDS),
        agent_max_turn_seconds=_int_env("CORTEX_AGENT_MAX_TURN_SECONDS", DEFAULT_MAX_TURN_SECONDS),
        agent_max_tool_result_bytes=_int_env("CORTEX_AGENT_MAX_TOOL_RESULT_BYTES", DEFAULT_MAX_TOOL_RESULT_BYTES),
        agent_max_response_tokens=_int_env("CORTEX_AGENT_MAX_RESPONSE_TOKENS", DEFAULT_MAX_RESPONSE_TOKENS),
        agent_conversation_page_size=_int_env("CORTEX_AGENT_CONVERSATION_PAGE", DEFAULT_CONVERSATION_PAGE),
        agent_message_page_size=_int_env("CORTEX_AGENT_MESSAGE_PAGE", DEFAULT_MESSAGE_PAGE),
        live_integrations_enabled=os.getenv("CORTEX_LIVE_INTEGRATIONS", "").strip().lower() in {"1", "true", "yes"},
        databricks_host=_optional_host("CORTEX_DATABRICKS_HOST", (".azuredatabricks.net", ".databricks.azure.cn")),
        databricks_http_path=os.getenv("CORTEX_DATABRICKS_HTTP_PATH") or None,
        databricks_warehouse_id=os.getenv("CORTEX_DATABRICKS_WAREHOUSE_ID") or None,
        databricks_allowed_catalogs=_csv_env("CORTEX_DATABRICKS_ALLOWED_CATALOGS"),
        databricks_allow_compute=os.getenv("CORTEX_DATABRICKS_ALLOW_COMPUTE", "").strip().lower() in {"1", "true", "yes"},
        adls_account=_optional_name("CORTEX_ADLS_ACCOUNT"),
        adls_allowed_containers=_csv_env("CORTEX_ADLS_ALLOWED_CONTAINERS"),
        adf_subscription_id=_optional_name("CORTEX_ADF_SUBSCRIPTION_ID"),
        adf_resource_group=_optional_name("CORTEX_ADF_RESOURCE_GROUP"),
        adf_factory_name=_optional_name("CORTEX_ADF_FACTORY_NAME"),
        retailsur_live_enabled=os.getenv("CORTEX_RETAILSUR_LIVE_ENABLED", "").strip().lower() in {"1", "true", "yes"},
        retailsur_storage_account=os.getenv("CORTEX_RETAILSUR_STORAGE_ACCOUNT") or None,
    )


def _toolset_env() -> str:
    value = os.getenv("CORTEX_FOUNDRY_TOOLSET", "core").strip().lower()
    if value not in {"core", "all"}:
        raise ValueError("CORTEX_FOUNDRY_TOOLSET must be core or all")
    return value


def _csv_env(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _optional_name(name: str) -> Optional[str]:
    value = (os.getenv(name) or "").strip()
    if not value:
        return None
    lowered = value.lower()
    if "://" in lowered or "/" in value or "\\" in value or "=" in value:
        raise ValueError(f"{name} must be a resource name, not a URL or connection string")
    return value


def _optional_host(name: str, suffixes: tuple[str, ...]) -> Optional[str]:
    value = (os.getenv(name) or "").strip()
    if not value:
        return None
    host = value.lower().removeprefix("https://").removeprefix("http://").split("/")[0]
    if ":" in host or "@" in host or not any(host.endswith(suffix) for suffix in suffixes):
        raise ValueError(f"{name} is not an allowed Databricks workspace host")
    return host
