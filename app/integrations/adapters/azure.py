"""Live Azure adapters. No network unless live integrations are explicitly enabled."""
from __future__ import annotations

from contextlib import contextmanager
import json
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
import urllib.request

from app.integrations.adapters.base import AdapterContext, AdapterResult, UnsupportedMixin, require_live
from app.integrations.errors import (
    AssetNotFound,
    AuthorizationDenied,
    ComputeNotPermitted,
    ComputeUnavailable,
    ProviderUnavailable,
)
from app.integrations.schemas import AssetDetail, AssetSummary, SemanticQuerySpec
from app.integrations.sql import require_ident, semantic_select


MAX_RESPONSE_BYTES = 4 * 1024 * 1024
TRANSIENT_STATUS = {429, 502, 503, 504}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would forward the bearer token to another host."""

    def redirect_request(self, *_args: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


@contextmanager
def _credential(context: AdapterContext):
    from azure.identity import AzureCliCredential, ManagedIdentityCredential

    with AzureCliCredential() if context.auth == "cli" else ManagedIdentityCredential() as credential:
        yield credential


@contextmanager
def _blob_service(context: AdapterContext):
    from azure.storage.blob import BlobServiceClient

    timeout = context.request_timeout()
    with _credential(context) as credential, BlobServiceClient(
        account_url=f"https://{context.binding_config.get('account')}.blob.core.windows.net",
        credential=credential,
        connection_timeout=timeout,
        read_timeout=timeout,
        retry_total=1,
    ) as client:
        yield client


def _in_scope(qualified: str, authorized: list[str]) -> bool:
    return any(qualified == item or qualified.startswith(f"{item}.") or qualified.startswith(f"{item}/") for item in authorized)


class DatabricksSqlAdapter(UnsupportedMixin):
    provider_type = "databricks_sql"

    def capabilities(self) -> list[str]:
        return ["verify", "semantic_query"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        host = context.binding_config.get("host")
        if not host:
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="No approved Databricks host is bound.")
        if not context.live_enabled:
            return AdapterResult(
                ok=False,
                capability="verify",
                failure_category="not_configured",
                notes="Live Databricks access is disabled. Offline development never starts a SQL warehouse.",
            )
        payload = _databricks_get(context, "/api/2.0/sql/warehouses")
        warehouses = payload.get("warehouses") or []
        warehouse_id = context.binding_config.get("warehouse_id")
        match = next((item for item in warehouses if item.get("id") == warehouse_id), None) if warehouse_id else (warehouses[0] if warehouses else None)
        state = (match or {}).get("state") or "UNKNOWN"
        if state in {"STOPPED", "STOPPING"}:
            return AdapterResult(
                ok=False,
                capability="verify",
                failure_category="compute_unavailable",
                data={"warehouse_state": state},
                notes="SQL Warehouse is stopped. Cortex Aion will not start it.",
            )
        return AdapterResult(ok=True, capability="verify", data={"warehouse_state": state}, notes="Warehouse metadata observed. Analytical queries remain separately authorized.")

    def semantic_query(self, context: AdapterContext, asset_id: str, spec: SemanticQuerySpec) -> AdapterResult:
        if not context.live_enabled:
            raise ProviderUnavailable("Live Databricks SQL is disabled.")
        if not context.allow_compute:
            raise ComputeNotPermitted("Semantic queries may start SQL Warehouse compute and are not enabled.")
        if not _in_scope(asset_id, context.authorized_resources):
            raise AuthorizationDenied("Table is outside the authorized resource scope.")
        parts = asset_id.split(".")
        if len(parts) != 3:
            raise AssetNotFound("Databricks table references must be catalog.schema.table.")
        sql, params = semantic_select(
            catalog=parts[0],
            schema=parts[1],
            table=parts[2],
            aggregation=spec.aggregation,
            measure=spec.measure_column,
            filters=[(item["column"], item["operator"], item.get("value")) for item in spec.filters],
            group_by=spec.group_by_columns,
            date_column=spec.date_column,
            date_from=spec.date_from,
            date_to=spec.date_to,
            max_rows=context.max_rows,
        )
        warehouse_id = context.binding_config.get("warehouse_id")
        # Submitting a statement to a stopped warehouse starts it.
        if _databricks_get(context, f"/api/2.0/sql/warehouses/{quote(str(warehouse_id), safe='')}").get("state") != "RUNNING":
            raise ComputeUnavailable("SQL Warehouse is not running. Cortex Aion will not start it.")
        payload = _databricks_post(
            context,
            "/api/2.0/sql/statements",
            {
                "warehouse_id": warehouse_id,
                "statement": sql,
                "parameters": [{"value": str(item)} for item in params],
                # Give up on the server first, so a slow statement is cancelled rather than orphaned.
                "wait_timeout": f"{max(5, min(10, int(context.request_timeout()) - 1))}s",
                "on_wait_timeout": "CANCEL",
                "disposition": "INLINE",
                "format": "JSON_ARRAY",
            },
        )
        status = ((payload.get("status") or {}).get("state") or "").upper()
        if status not in {"SUCCEEDED", "SUCCESS"}:
            return AdapterResult(
                ok=False,
                capability="semantic_query",
                failure_category="compute_unavailable" if status in {"PENDING", "RUNNING"} else "invalid_configuration",
                notes="Databricks did not complete the bounded statement.",
            )
        data_array = ((payload.get("result") or {}).get("data_array")) or []
        return AdapterResult(
            ok=True,
            capability="semantic_query",
            data={"rows": data_array[: context.max_rows], "statement_id": payload.get("statement_id"), "sql_shape": "semantic_select"},
            notes="Executed through the authorized Databricks SQL adapter.",
        )


class UnityCatalogAdapter(UnsupportedMixin):
    provider_type = "unity_catalog"

    def capabilities(self) -> list[str]:
        return ["verify", "discover", "inspect"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        if not context.binding_config.get("host"):
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="No approved Unity Catalog host is bound.")
        if not context.live_enabled:
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="Live Unity Catalog access is disabled.")
        payload = _databricks_get(context, "/api/2.1/unity-catalog/catalogs")
        names = [item.get("name") for item in payload.get("catalogs") or [] if item.get("name")]
        allowed = [name for name in names if _in_scope(name, context.authorized_resources)]
        return AdapterResult(ok=True, capability="verify", data={"catalogs_observed": allowed}, notes="Authorized catalogs only. Unity Catalog remains authoritative.")

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        require_live(context)
        assets: list[AssetSummary] = []
        catalogs = _databricks_get(context, "/api/2.1/unity-catalog/catalogs").get("catalogs") or []
        for catalog in catalogs:
            name = catalog.get("name")
            if not name or not _in_scope(name, context.authorized_resources):
                continue
            require_ident(name, field="catalog")
            assets.append(AssetSummary(id=name, kind="catalog", name=name, qualified_name=name, authorized=True, provenance="live_azure"))
            schemas = _databricks_get(context, f"/api/2.1/unity-catalog/schemas?catalog_name={quote(name)}").get("schemas") or []
            for schema in schemas:
                schema_name = schema.get("name")
                if not schema_name:
                    continue
                qualified_schema = f"{name}.{schema_name}"
                if not _in_scope(qualified_schema, context.authorized_resources) and not _in_scope(name, context.authorized_resources):
                    continue
                assets.append(AssetSummary(id=qualified_schema, kind="schema", name=schema_name, qualified_name=qualified_schema, authorized=True, parent_id=name, provenance="live_azure"))
                tables = _databricks_get(context, f"/api/2.1/unity-catalog/tables?catalog_name={quote(name)}&schema_name={quote(schema_name)}").get("tables") or []
                for table in tables:
                    table_name = table.get("name")
                    if not table_name:
                        continue
                    qualified = f"{qualified_schema}.{table_name}"
                    if not _in_scope(qualified, context.authorized_resources) and not _in_scope(qualified_schema, context.authorized_resources):
                        continue
                    if len(assets) >= context.max_rows:
                        return assets
                    assets.append(AssetSummary(id=qualified, kind="table", name=table_name, qualified_name=qualified, authorized=True, parent_id=qualified_schema, provenance="live_azure"))
        return assets

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        require_live(context)
        if not _in_scope(asset_id, context.authorized_resources):
            raise AuthorizationDenied("This Unity Catalog asset is outside the authorized scope.")
        parts = asset_id.split(".")
        if len(parts) != 3:
            raise AssetNotFound("Inspect supports catalog.schema.table references.")
        for part in parts:
            require_ident(part)
        payload = _databricks_get(context, f"/api/2.1/unity-catalog/tables/{quote(parts[0])}.{quote(parts[1])}.{quote(parts[2])}")
        columns = [{"name": item.get("name"), "type": item.get("type_name") or item.get("type_text")} for item in payload.get("columns") or []]
        return AssetDetail(
            id=asset_id,
            kind="table",
            name=parts[2],
            qualified_name=asset_id,
            authorized=True,
            parent_id=f"{parts[0]}.{parts[1]}",
            columns=columns,
            metadata={"storage_location_omitted": True},
            provenance="live_azure",
        )


class AdlsGen2Adapter(UnsupportedMixin):
    provider_type = "adls_gen2"

    def capabilities(self) -> list[str]:
        return ["verify", "discover", "inspect", "preview"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        account = context.binding_config.get("account")
        if not account:
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="No approved ADLS account is bound.")
        if not context.live_enabled:
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="Live ADLS access is disabled.")
        observed = []
        with _blob_service(context) as client:
            for container in context.authorized_resources:
                name = container.split("/")[0]
                context.request_timeout()
                try:
                    client.get_container_client(name).get_container_properties()
                    observed.append(name)
                except Exception:
                    continue
        if not observed:
            return AdapterResult(ok=False, capability="verify", failure_category="authorization_denied", notes="No authorized container was observable.")
        return AdapterResult(ok=True, capability="verify", data={"containers": observed}, notes="Container metadata only. Files are not downloaded.")

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        require_live(context)
        assets: list[AssetSummary] = []
        with _blob_service(context) as client:
            for resource in context.authorized_resources:
                container = resource.split("/")[0]
                prefix = "/".join(resource.split("/")[1:])
                container_client = client.get_container_client(container)
                assets.append(AssetSummary(id=container, kind="container", name=container, qualified_name=container, authorized=True, provenance="live_azure"))
                count = 0
                for blob in container_client.list_blobs(name_starts_with=prefix or None):
                    count += 1
                    context.request_timeout()
                    if count > context.max_rows:
                        break
                    qualified = f"{container}/{blob.name}"
                    if not _in_scope(qualified, context.authorized_resources) and not _in_scope(container, context.authorized_resources):
                        continue
                    assets.append(AssetSummary(id=qualified, kind="file", name=blob.name.rsplit("/", 1)[-1], qualified_name=qualified, authorized=True, parent_id=container, provenance="live_azure"))
        return assets

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        require_live(context)
        if not _in_scope(asset_id, context.authorized_resources):
            raise AuthorizationDenied("This ADLS path is outside the authorized scope.")
        container, _, blob = asset_id.partition("/")
        with _blob_service(context) as client:
            if blob:
                props = client.get_blob_client(container, blob).get_blob_properties()
            else:
                props = client.get_container_client(container).get_container_properties()
        if not blob:
            return AssetDetail(id=asset_id, kind="container", name=container, qualified_name=asset_id, authorized=True, metadata={"last_modified": str(props.last_modified)}, provenance="live_azure")
        return AssetDetail(
            id=asset_id,
            kind="file",
            name=blob.rsplit("/", 1)[-1],
            qualified_name=asset_id,
            authorized=True,
            parent_id=container,
            metadata={"size_bytes": props.size, "content_type": props.content_settings.content_type if props.content_settings else None},
            provenance="live_azure",
        )

    def preview(self, context: AdapterContext, asset_id: str) -> AdapterResult:
        require_live(context)
        if not _in_scope(asset_id, context.authorized_resources):
            raise AuthorizationDenied("This ADLS path is outside the authorized scope.")
        container, _, blob = asset_id.partition("/")
        if not blob:
            raise AssetNotFound("Preview requires a file path.")
        with _blob_service(context) as client:
            payload = client.get_blob_client(container, blob).download_blob(offset=0, length=min(65_536, context.max_result_bytes)).readall()
        return AdapterResult(
            ok=True,
            capability="preview",
            data={"bytes": len(payload), "truncated": True, "text_preview": payload[:2000].decode("utf-8", errors="replace")},
            notes="Bounded ADLS preview. The object was not fully downloaded.",
        )


class DataFactoryAdapter(UnsupportedMixin):
    provider_type = "azure_data_factory"

    def capabilities(self) -> list[str]:
        return ["verify", "operations_observe"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        if not all(context.binding_config.get(key) for key in ("subscription_id", "resource_group", "factory_name")):
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="No approved Data Factory binding is present.")
        if not context.live_enabled:
            return AdapterResult(ok=False, capability="verify", failure_category="not_configured", notes="Live Data Factory monitoring is disabled.")
        payload = _arm_get(context, _factory_path(context) + "/pipelines?api-version=2018-06-01")
        names = [item.get("name") for item in payload.get("value") or [] if item.get("name")]
        allowed = [name for name in names if _in_scope(name, context.authorized_resources)] if context.authorized_resources else names
        return AdapterResult(ok=True, capability="verify", data={"pipelines_observed": allowed[: context.max_rows]}, notes="Pipeline identifiers only. Cortex Aion does not orchestrate ADF.")

    def operations(self, context: AdapterContext) -> AdapterResult:
        require_live(context)
        query = _arm_post(
            context,
            _factory_path(context) + "/queryPipelineRuns?api-version=2018-06-01",
            {"lastUpdatedAfter": "1970-01-01T00:00:00.0000000Z", "lastUpdatedBefore": "2100-01-01T00:00:00.0000000Z"},
        )
        runs = []
        for item in (query.get("value") or [])[: context.max_rows]:
            pipeline = item.get("pipelineName")
            if context.authorized_resources and pipeline and not _in_scope(pipeline, context.authorized_resources):
                continue
            runs.append(
                {
                    "pipeline_id": pipeline,
                    "name": pipeline,
                    "status": str(item.get("status") or "unknown").lower(),
                    "run_id": item.get("runId"),
                    "started_at": item.get("runStart"),
                    "completed_at": item.get("runEnd"),
                    "duration_ms": item.get("durationInMs"),
                    "error": ((item.get("message") or "")[:240]) or None,
                }
            )
        return AdapterResult(ok=True, capability="operations_observe", data={"runs": runs, "labelled": "live"}, notes="Normalized ADF run observations. Azure remains the execution owner.")


class FoundryRuntimeAdapter(UnsupportedMixin):
    provider_type = "foundry"

    def capabilities(self) -> list[str]:
        return ["verify"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        configured = bool(context.binding_config.get("configured"))
        tools = bool(context.binding_config.get("tools_enabled"))
        return AdapterResult(
            ok=False,
            capability="verify",
            failure_category=None if configured else "not_configured",
            data={"configured": configured, "tools_enabled": tools},
            notes="Foundry readiness is owned by the existing runtime contracts. This connection does not invoke the agent.",
        )


def _databricks_get(context: AdapterContext, path: str) -> dict[str, Any]:
    return _databricks_request(context, "GET", path)


def _databricks_post(context: AdapterContext, path: str, body: dict[str, Any]) -> dict[str, Any]:
    return _databricks_request(context, "POST", path, body)


def _databricks_request(context: AdapterContext, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    require_live(context)
    token = _entra_token(context, "2ff814a6-3304-4ab8-85cb-cd0e6f879c1d/.default")
    return _http_json(context, method, f"https://{context.binding_config.get('host')}{path}", token, body)


def _http_json(context: AdapterContext, method: str, url: str, token: str, body: dict[str, Any] | None) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    # Only GET is repeated, once: a repeated POST could start a second statement.
    for last_attempt in (False, True) if method == "GET" else (True,):
        try:
            with _opener.open(request, timeout=context.request_timeout()) as response:
                payload = response.read(MAX_RESPONSE_BYTES + 1)
            if len(payload) > MAX_RESPONSE_BYTES:
                raise ProviderUnavailable("The provider response exceeded the size limit.")
            return json.loads(payload.decode("utf-8") or "{}")
        except (HTTPError, URLError) as exc:
            if last_attempt or (isinstance(exc, HTTPError) and exc.code not in TRANSIENT_STATUS):
                raise
            time.sleep(0.5)
    raise AssertionError("unreachable")


def _factory_path(context: AdapterContext) -> str:
    sub = context.binding_config["subscription_id"]
    group = context.binding_config["resource_group"]
    factory = context.binding_config["factory_name"]
    return f"https://management.azure.com/subscriptions/{sub}/resourceGroups/{group}/providers/Microsoft.DataFactory/factories/{factory}"


def _arm_get(context: AdapterContext, url: str) -> dict[str, Any]:
    return _arm_request(context, "GET", url)


def _arm_post(context: AdapterContext, url: str, body: dict[str, Any]) -> dict[str, Any]:
    return _arm_request(context, "POST", url, body)


def _arm_request(context: AdapterContext, method: str, url: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    require_live(context)
    return _http_json(context, method, url, _entra_token(context, "https://management.azure.com/.default"), body)


def _entra_token(context: AdapterContext, scope: str) -> str:
    with _credential(context) as credential:
        return credential.get_token(scope).token
