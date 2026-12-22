"""Process configuration. Invalid modes fail explicitly; there is no live→demo fallback."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import tempfile
from typing import Optional
from urllib.parse import parse_qs, urlsplit

APP_VERSION = "0.9.0-rc.1"
ALLOWED_MODES = ("demo", "azure")
ALLOWED_AUTH = ("cli", "managed_identity")
# Anything not listed here is treated as deployed, so a typo or "staging" fails closed.
DEVELOPMENT_ENVIRONMENTS = frozenset({"local", "development", "dev", "test", "ci"})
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
DEFAULT_AGENT_TURNS_PER_DAY = 200
DEFAULT_EXPENSIVE_CONCURRENCY = 2
DEFAULT_EXPENSIVE_PER_MINUTE = 30
# The public demonstration must not hold anything that leads to private data, so their mere presence stops startup.
PUBLIC_DEMO_FORBIDDEN = (
    "CORTEX_DATABASE_URL",
    "CORTEX_STORAGE_ACCOUNT",
    "CORTEX_SILVER_PATH",
    "CORTEX_QUARANTINE_PATH",
    "CORTEX_RETAILSUR_STORAGE_ACCOUNT",
    "CORTEX_DATABRICKS_HOST",
    "CORTEX_DATABRICKS_HTTP_PATH",
    "CORTEX_DATABRICKS_WAREHOUSE_ID",
    "CORTEX_DATABRICKS_ALLOWED_CATALOGS",
    "CORTEX_ADLS_ACCOUNT",
    "CORTEX_ADLS_ALLOWED_CONTAINERS",
    "CORTEX_ADF_SUBSCRIPTION_ID",
    "CORTEX_ADF_RESOURCE_GROUP",
    "CORTEX_ADF_FACTORY_NAME",
    "FOUNDRY_PROJECT_ENDPOINT",
    "FOUNDRY_AGENT_NAME",
    # Azure identities: a managed identity assigned to the container appears as the last two.
    "AZURE_CLIENT_ID",
    "AZURE_CLIENT_SECRET",
    "AZURE_FEDERATED_TOKEN_FILE",
    "IDENTITY_ENDPOINT",
    "MSI_ENDPOINT",
)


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
    require_durable_state: bool = False
    agent_max_turns_per_day: int = DEFAULT_AGENT_TURNS_PER_DAY
    expensive_concurrency: int = DEFAULT_EXPENSIVE_CONCURRENCY
    expensive_per_minute: int = DEFAULT_EXPENSIVE_PER_MINUTE
    public_demo: bool = False

    @property
    def deployed(self) -> bool:
        return self.environment not in DEVELOPMENT_ENVIRONMENTS

    def harness_permitted(self) -> bool:
        return self.agent_harness_enabled and not self.deployed

    def development_tool_endpoint_permitted(self) -> bool:
        return not self.deployed

    @property
    def foundry_configured(self) -> bool:
        endpoint = urlsplit(self.foundry_project_endpoint or "")
        return bool(
            self.foundry_enabled
            and self.foundry_agent_name
            and endpoint.scheme == "https"
            and (endpoint.hostname or "").endswith(".services.ai.azure.com")
            and not endpoint.username and not endpoint.password and not endpoint.query and not endpoint.fragment
            and endpoint.path.startswith("/api/projects/")
            and len(endpoint.path.rstrip("/").split("/")) == 4
        )

    @property
    def agent_status(self) -> str:
        return "configured" if self.foundry_configured else "not_configured"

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
        for prefix in ("postgresql://", "postgres://"):
            if explicit.startswith(prefix):
                return "postgresql+psycopg://" + explicit.removeprefix(prefix)
        if not explicit.startswith(("sqlite://", "postgresql+psycopg://")):
            raise ValueError("CORTEX_DATABASE_URL must be a sqlite or postgresql URL")
        return explicit
    path_value = os.getenv("CORTEX_DB_PATH")
    path = Path(path_value) if path_value else DEFAULT_DB_PATH
    return sqlite_url_for_path(path)


def resolve_data_storage_path() -> Path:
    raw = os.getenv("CORTEX_DATA_STORAGE_PATH")
    path = Path(raw) if raw else DEFAULT_DATA_STORAGE_PATH
    resolved = path if path.is_absolute() else (REPO_ROOT / path)
    try:
        resolved.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError("CORTEX_DATA_STORAGE_PATH cannot be created") from exc
    return resolved


def _int_env(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    if value > maximum:
        raise ValueError(f"{name} must not exceed {maximum}")
    return value


def load_settings() -> Settings:
    mode = os.getenv("CORTEX_MODE", "demo")
    if mode not in ALLOWED_MODES:
        raise ValueError("CORTEX_MODE must be demo or azure")
    auth = os.getenv("CORTEX_AUTH", "cli")
    if auth not in ALLOWED_AUTH:
        raise ValueError("Unsupported authentication mode")
    seed_raw = os.getenv("CORTEX_SEED_ON_STARTUP", "1").strip().lower()
    public_demo = _strict_flag("CORTEX_PUBLIC_DEMO")
    # Always a throwaway folder of this process, whatever other storage is configured.
    demo_root = Path(tempfile.gettempdir()) / f"cortex-public-demo-{os.getpid()}"
    settings = Settings(
        mode=mode,
        environment=os.getenv("CORTEX_ENV", "local").strip().lower() or "local",
        auth=auth,
        storage_account=os.getenv("CORTEX_STORAGE_ACCOUNT") or None,
        silver_path=os.getenv("CORTEX_SILVER_PATH") or None,
        quarantine_path=os.getenv("CORTEX_QUARANTINE_PATH") or None,
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        database_url=f"sqlite:///{demo_root / 'pristine.sqlite'}" if public_demo else resolve_database_url(),
        data_storage_path=demo_root / "dataset-files" if public_demo else resolve_data_storage_path(),
        local_identity_id="demo-visitor" if public_demo else os.getenv("CORTEX_LOCAL_IDENTITY_ID", DEFAULT_IDENTITY_ID),
        local_identity_name="Demo visitor" if public_demo else os.getenv("CORTEX_LOCAL_IDENTITY_NAME", DEFAULT_IDENTITY_NAME),
        seed_on_startup=public_demo or seed_raw not in {"0", "false", "no"},
        max_upload_bytes=_int_env("CORTEX_MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES, 100 * 1024 * 1024),
        max_tabular_rows=_int_env("CORTEX_MAX_TABULAR_ROWS", DEFAULT_MAX_TABULAR_ROWS, 1_000_000),
        max_columns=_int_env("CORTEX_MAX_COLUMNS", DEFAULT_MAX_COLUMNS, 1_000),
        max_preview_page=_int_env("CORTEX_MAX_PREVIEW_PAGE", DEFAULT_MAX_PREVIEW_PAGE, 500),
        max_cell_length=_int_env("CORTEX_MAX_CELL_LENGTH", DEFAULT_MAX_CELL_LENGTH, 65_536),
        max_json_depth=_int_env("CORTEX_MAX_JSON_DEPTH", DEFAULT_MAX_JSON_DEPTH, 16),
        max_storage_bytes=_int_env("CORTEX_MAX_STORAGE_BYTES", DEFAULT_MAX_STORAGE_BYTES, 50 * 1024**3),
        agent_harness_enabled=_flag("CORTEX_AGENT_HARNESS"),
        foundry_project_endpoint=os.getenv("FOUNDRY_PROJECT_ENDPOINT") or None,
        foundry_agent_name=os.getenv("FOUNDRY_AGENT_NAME") or None,
        foundry_enabled=_flag("CORTEX_FOUNDRY_ENABLED"),
        foundry_tools_enabled=_flag("CORTEX_FOUNDRY_TOOLS_ENABLED"),
        foundry_inline_tools=_flag("CORTEX_FOUNDRY_INLINE_TOOLS"),
        foundry_toolset=_toolset_env(),
        agent_max_tool_calls=_int_env("CORTEX_AGENT_MAX_TOOL_CALLS", DEFAULT_MAX_TOOL_CALLS, 20),
        agent_max_continuation_rounds=_int_env("CORTEX_AGENT_MAX_CONTINUATION_ROUNDS", DEFAULT_MAX_CONTINUATION_ROUNDS, 10),
        agent_max_turn_seconds=_int_env("CORTEX_AGENT_MAX_TURN_SECONDS", DEFAULT_MAX_TURN_SECONDS, 120),
        agent_max_tool_result_bytes=_int_env("CORTEX_AGENT_MAX_TOOL_RESULT_BYTES", DEFAULT_MAX_TOOL_RESULT_BYTES, 65_536),
        agent_max_response_tokens=_int_env("CORTEX_AGENT_MAX_RESPONSE_TOKENS", DEFAULT_MAX_RESPONSE_TOKENS, 8_000),
        agent_conversation_page_size=_int_env("CORTEX_AGENT_CONVERSATION_PAGE", DEFAULT_CONVERSATION_PAGE, 100),
        agent_message_page_size=_int_env("CORTEX_AGENT_MESSAGE_PAGE", DEFAULT_MESSAGE_PAGE, 500),
        live_integrations_enabled=_flag("CORTEX_LIVE_INTEGRATIONS"),
        databricks_host=_optional_host("CORTEX_DATABRICKS_HOST", (".azuredatabricks.net", ".databricks.azure.cn")),
        databricks_http_path=os.getenv("CORTEX_DATABRICKS_HTTP_PATH") or None,
        databricks_warehouse_id=os.getenv("CORTEX_DATABRICKS_WAREHOUSE_ID") or None,
        databricks_allowed_catalogs=_csv_env("CORTEX_DATABRICKS_ALLOWED_CATALOGS"),
        databricks_allow_compute=_flag("CORTEX_DATABRICKS_ALLOW_COMPUTE"),
        adls_account=_optional_name("CORTEX_ADLS_ACCOUNT"),
        adls_allowed_containers=_csv_env("CORTEX_ADLS_ALLOWED_CONTAINERS"),
        adf_subscription_id=_optional_name("CORTEX_ADF_SUBSCRIPTION_ID"),
        adf_resource_group=_optional_name("CORTEX_ADF_RESOURCE_GROUP"),
        adf_factory_name=_optional_name("CORTEX_ADF_FACTORY_NAME"),
        retailsur_live_enabled=_flag("CORTEX_RETAILSUR_LIVE_ENABLED"),
        retailsur_storage_account=os.getenv("CORTEX_RETAILSUR_STORAGE_ACCOUNT") or None,
        require_durable_state=_flag("CORTEX_REQUIRE_DURABLE_STATE"),
        agent_max_turns_per_day=_int_env("CORTEX_AGENT_MAX_TURNS_PER_DAY", DEFAULT_AGENT_TURNS_PER_DAY, 5_000),
        expensive_concurrency=_int_env("CORTEX_EXPENSIVE_CONCURRENCY", DEFAULT_EXPENSIVE_CONCURRENCY, 16),
        expensive_per_minute=_int_env("CORTEX_EXPENSIVE_PER_MINUTE", DEFAULT_EXPENSIVE_PER_MINUTE, 600),
        public_demo=public_demo,
    )
    validate_settings(settings)
    return settings


def validate_settings(settings: Settings) -> None:
    """Reject unsafe or contradictory combinations. Messages name variables, never values."""
    problems: list[str] = []
    azure_features = (
        settings.mode == "azure"
        or settings.foundry_enabled
        or settings.live_integrations_enabled
        or settings.retailsur_live_enabled
    )
    if settings.public_demo:
        enabled = [
            name
            for name, on in (
                ("CORTEX_FOUNDRY_ENABLED", settings.foundry_enabled),
                ("CORTEX_FOUNDRY_TOOLS_ENABLED", settings.foundry_tools_enabled),
                ("CORTEX_LIVE_INTEGRATIONS", settings.live_integrations_enabled),
                ("CORTEX_DATABRICKS_ALLOW_COMPUTE", settings.databricks_allow_compute),
                ("CORTEX_RETAILSUR_LIVE_ENABLED", settings.retailsur_live_enabled),
                ("CORTEX_AGENT_HARNESS", settings.agent_harness_enabled),
                ("CORTEX_REQUIRE_DURABLE_STATE", settings.require_durable_state),
            )
            if on
        ]
        if settings.mode != "demo":
            enabled.append("CORTEX_MODE=azure")
        enabled += [name for name in PUBLIC_DEMO_FORBIDDEN if os.getenv(name)]
        if enabled:
            problems.append("CORTEX_PUBLIC_DEMO cannot be combined with " + ", ".join(enabled))
    if settings.deployed:
        if settings.agent_harness_enabled:
            problems.append("CORTEX_AGENT_HARNESS cannot be enabled outside local development")
        if azure_features and settings.auth != "managed_identity":
            problems.append("CORTEX_AUTH must be managed_identity when Azure features are enabled in a deployed environment")
        if ":memory:" in settings.database_url or settings.database_url == "sqlite://":
            problems.append("CORTEX_DATABASE_URL cannot be in-memory in a deployed environment")
        if settings.database_url.startswith("postgresql"):
            sslmode = parse_qs(urlsplit(settings.database_url).query).get("sslmode", [""])[0]
            if sslmode not in {"require", "verify-ca", "verify-full"}:
                problems.append("CORTEX_DATABASE_URL must set sslmode=require or stricter in a deployed environment")
    if settings.require_durable_state and not settings.database_url.startswith("postgresql"):
        problems.append("CORTEX_REQUIRE_DURABLE_STATE needs a PostgreSQL CORTEX_DATABASE_URL")
    if settings.foundry_enabled and not settings.foundry_configured:
        problems.append("CORTEX_FOUNDRY_ENABLED needs a valid FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_AGENT_NAME")
    if settings.retailsur_live_enabled and not settings.retailsur_storage_account:
        problems.append("CORTEX_RETAILSUR_LIVE_ENABLED needs CORTEX_RETAILSUR_STORAGE_ACCOUNT")
    if settings.live_integrations_enabled:
        adf = (settings.adf_subscription_id, settings.adf_resource_group, settings.adf_factory_name)
        if not (settings.databricks_host or settings.adls_account or all(adf)):
            problems.append("CORTEX_LIVE_INTEGRATIONS needs at least one trusted operator binding")
        if any(adf) and not all(adf):
            problems.append("CORTEX_ADF_SUBSCRIPTION_ID, CORTEX_ADF_RESOURCE_GROUP and CORTEX_ADF_FACTORY_NAME must be set together")
        if settings.databricks_host and not settings.databricks_allowed_catalogs:
            problems.append("CORTEX_DATABRICKS_HOST needs CORTEX_DATABRICKS_ALLOWED_CATALOGS")
        if settings.adls_account and not settings.adls_allowed_containers:
            problems.append("CORTEX_ADLS_ACCOUNT needs CORTEX_ADLS_ALLOWED_CONTAINERS")
    if problems:
        raise ValueError("Unsafe configuration: " + "; ".join(problems))


def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


def _strict_flag(name: str) -> bool:
    value = os.getenv(name, "").strip().lower()
    if value not in {"", "0", "false", "no", "1", "true", "yes"}:
        raise ValueError(f"{name} must be 1 or 0")
    return _flag(name)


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
