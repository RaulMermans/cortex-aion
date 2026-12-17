"""Explicit synthetic catalog fixture. Not a production Azure provider."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.integrations.adapters.base import AdapterContext, AdapterResult, UnsupportedMixin
from app.integrations.errors import AssetNotFound, AuthorizationDenied, ProviderUnavailable
from app.integrations.schemas import AssetDetail, AssetSummary, SemanticQuerySpec

HORIZON_BOOKINGS = [
    {"booking_id": "B-1001", "property": "Harbour", "nights": 2, "amount": 420, "status": "confirmed"},
    {"booking_id": "B-1002", "property": "Harbour", "nights": 1, "amount": 190, "status": "cancelled"},
    {"booking_id": "B-1003", "property": "Atelier", "nights": 3, "amount": 870, "status": "confirmed"},
    {"booking_id": "B-1004", "property": "Atelier", "nights": 2, "amount": 540, "status": "confirmed"},
]

TABLES = {
    "horizon_demo.hospitality.bookings": {
        "name": "bookings",
        "kind": "table",
        "parent": "horizon_demo.hospitality",
        "columns": [
            {"name": "booking_id", "type": "string"},
            {"name": "property", "type": "string"},
            {"name": "nights", "type": "integer"},
            {"name": "amount", "type": "decimal"},
            {"name": "status", "type": "string"},
        ],
        "rows": HORIZON_BOOKINGS,
    },
    "horizon_demo.hospitality.properties": {
        "name": "properties",
        "kind": "table",
        "parent": "horizon_demo.hospitality",
        "columns": [
            {"name": "property_id", "type": "string"},
            {"name": "name", "type": "string"},
            {"name": "city", "type": "string"},
        ],
        "rows": [
            {"property_id": "P-1", "name": "Harbour", "city": "Lisbon"},
            {"property_id": "P-2", "name": "Atelier", "city": "Porto"},
        ],
    },
    "finance.payroll.employees": {
        "name": "employees",
        "kind": "table",
        "parent": "finance.payroll",
        "columns": [{"name": "employee_id", "type": "string"}],
        "rows": [{"employee_id": "hidden"}],
        "unauthorized": True,
    },
}

CONTAINERS = {
    "demo-container/hospitality/bookings.csv": {
        "name": "bookings.csv",
        "kind": "file",
        "parent": "demo-container",
        "columns": TABLES["horizon_demo.hospitality.bookings"]["columns"],
        "rows": HORIZON_BOOKINGS,
    }
}

PIPELINES = [
    {
        "pipeline_id": "pl_horizon_nightly",
        "name": "Horizon nightly (synthetic)",
        "status": "succeeded",
        "run_id": "run_synthetic_001",
        "started_at": "2026-12-14T02:00:00+00:00",
        "completed_at": "2026-12-14T02:04:12+00:00",
        "duration_ms": 252_000,
        "error": None,
    },
    {
        "pipeline_id": "pl_horizon_nightly",
        "name": "Horizon nightly (synthetic)",
        "status": "failed",
        "run_id": "run_synthetic_002",
        "started_at": "2026-12-15T02:00:00+00:00",
        "completed_at": "2026-12-15T02:01:04+00:00",
        "duration_ms": 64_000,
        "error": "activity_failed",
    },
]


def _in_scope(qualified: str, authorized: list[str]) -> bool:
    if not authorized:
        return False
    for item in authorized:
        if qualified == item or qualified.startswith(f"{item}.") or qualified.startswith(f"{item}/"):
            return True
    return False


class SyntheticCatalogAdapter(UnsupportedMixin):
    provider_type = "synthetic"

    def capabilities(self) -> list[str]:
        return ["discover", "inspect", "verify", "semantic_query", "preview", "operations_observe"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        if context.binding_config.get("mode") == "unavailable":
            return AdapterResult(
                ok=False,
                capability="verify",
                failure_category="authorization_denied",
                notes="Synthetic provider simulated a permission failure.",
                labelled_synthetic=True,
            )
        return AdapterResult(
            ok=True,
            capability="verify",
            data={"observed": ["discover", "inspect", "semantic_query", "operations_observe"]},
            notes="Synthetic catalog fixture. Not live Azure.",
            labelled_synthetic=True,
        )

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        if context.binding_config.get("mode") == "unavailable":
            raise ProviderUnavailable("Synthetic provider is simulating unavailability.")
        assets = [
            AssetSummary(id="horizon_demo", kind="catalog", name="horizon_demo", qualified_name="horizon_demo", authorized=_in_scope("horizon_demo", context.authorized_resources), provenance="synthetic_demo"),
            AssetSummary(id="horizon_demo.hospitality", kind="schema", name="hospitality", qualified_name="horizon_demo.hospitality", authorized=_in_scope("horizon_demo.hospitality", context.authorized_resources), parent_id="horizon_demo", provenance="synthetic_demo"),
        ]
        for key, table in TABLES.items():
            authorized = _in_scope(key, context.authorized_resources) and not table.get("unauthorized")
            if authorized:
                assets.append(
                    AssetSummary(
                        id=key,
                        kind="table",
                        name=table["name"],
                        qualified_name=key,
                        authorized=True,
                        parent_id=table["parent"],
                        provenance="synthetic_demo",
                        notes="Synthetic fixture",
                    )
                )
        for key, item in CONTAINERS.items():
            if _in_scope(key, context.authorized_resources) or _in_scope("demo-container", context.authorized_resources):
                assets.append(
                    AssetSummary(
                        id=key,
                        kind="file",
                        name=item["name"],
                        qualified_name=key,
                        authorized=True,
                        parent_id=item["parent"],
                        provenance="synthetic_demo",
                    )
                )
        return assets

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        table = TABLES.get(asset_id) or CONTAINERS.get(asset_id)
        if table is None:
            raise AssetNotFound("Asset is not present in the synthetic catalog.")
        scoped = _in_scope(asset_id, context.authorized_resources) or _in_scope(str(table.get("parent")), context.authorized_resources)
        if table.get("unauthorized") or not scoped:
            raise AuthorizationDenied("This asset is outside the authorized resource scope.")
        return AssetDetail(
            id=asset_id,
            kind=table["kind"],  # type: ignore[arg-type]
            name=table["name"],
            qualified_name=asset_id,
            authorized=True,
            parent_id=table.get("parent"),
            columns=list(table["columns"]),
            metadata={"row_count": len(table.get("rows") or []), "labelled": "synthetic"},
            provenance="synthetic_demo",
            notes="Synthetic fixture. Not live Azure data.",
        )

    def semantic_query(self, context: AdapterContext, asset_id: str, spec: SemanticQuerySpec) -> AdapterResult:
        detail = self.inspect(context, asset_id)
        table = TABLES.get(asset_id) or CONTAINERS.get(asset_id)
        rows = list(table.get("rows") or [])
        columns = {item["name"] for item in detail.columns}
        if spec.measure_column and spec.measure_column not in columns and spec.aggregation != "count":
            return AdapterResult(ok=False, capability="semantic_query", failure_category="invalid_configuration", notes="Measure column is not in the inspected schema.", labelled_synthetic=True)
        filtered = [row for row in rows if _row_matches(row, spec)]
        value = _aggregate(filtered, spec)
        series = []
        if spec.group_by_columns:
            groups: dict[str, list[dict[str, Any]]] = {}
            for row in filtered:
                key = "|".join(str(row.get(col, "")) for col in spec.group_by_columns)
                groups.setdefault(key, []).append(row)
            for key, group_rows in groups.items():
                series.append({"key": key, "value": _aggregate(group_rows, spec), "count": len(group_rows)})
        bounded = series[: context.max_rows]
        return AdapterResult(
            ok=True,
            capability="semantic_query",
            data={
                "value": value,
                "matching_row_count": len(filtered),
                "source_row_count": len(rows),
                "series": bounded,
                "truncated": len(series) > context.max_rows,
                "provenance": "synthetic_demo",
                "ontology_revision_id": spec.ontology_revision_id,
                "metric_id": spec.metric_id,
            },
            labelled_synthetic=True,
            notes="Synthetic catalog execution. Not Databricks.",
        )

    def preview(self, context: AdapterContext, asset_id: str) -> AdapterResult:
        table = TABLES.get(asset_id) or CONTAINERS.get(asset_id)
        if table is None:
            raise AssetNotFound("Asset is not present in the synthetic catalog.")
        self.inspect(context, asset_id)
        rows = list(table.get("rows") or [])[: min(20, context.max_rows)]
        return AdapterResult(ok=True, capability="preview", data={"rows": rows, "labelled": "synthetic"}, labelled_synthetic=True)

    def operations(self, context: AdapterContext) -> AdapterResult:
        return AdapterResult(
            ok=True,
            capability="operations_observe",
            data={"runs": PIPELINES, "observed_at": datetime.now(timezone.utc).isoformat(), "labelled": "synthetic"},
            labelled_synthetic=True,
            notes="Normalized synthetic Data Factory-shaped observations.",
        )


def _row_matches(row: dict[str, Any], spec: SemanticQuerySpec) -> bool:
    for item in spec.filters:
        column = item.get("column")
        operator = item.get("operator")
        value = item.get("value")
        cell = row.get(column)
        if operator == "eq" and str(cell) != str(value):
            return False
        if operator == "neq" and str(cell) == str(value):
            return False
    if spec.date_column and (spec.date_from or spec.date_to):
        cell = str(row.get(spec.date_column) or "")
        if spec.date_from and cell < spec.date_from:
            return False
        if spec.date_to and cell > spec.date_to:
            return False
    return True


def _aggregate(rows: list[dict[str, Any]], spec: SemanticQuerySpec) -> float | int | None:
    if spec.aggregation == "count":
        return len(rows)
    values = [row.get(spec.measure_column) for row in rows if spec.measure_column]
    numbers = [float(item) for item in values if item is not None]
    if spec.aggregation == "sum":
        return sum(numbers)
    if spec.aggregation == "average":
        return (sum(numbers) / len(numbers)) if numbers else None
    if spec.aggregation == "min":
        return min(numbers) if numbers else None
    if spec.aggregation == "max":
        return max(numbers) if numbers else None
    if spec.aggregation == "count_distinct":
        return len({str(item) for item in values if item is not None})
    return None
