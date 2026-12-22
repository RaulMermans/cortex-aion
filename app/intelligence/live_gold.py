"""Read-only, bounded reader for the RetailSur Gold table. Never substitute fixtures or raw Parquet globs."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import re
from typing import Any
from urllib.parse import unquote

TABLE = "dbw_cortex_aion_dev.retailsur.gold_facturacion_diaria"
CONTAINER = "gold"
PREFIX = "retailsur/delta/facturacion_diaria"
MAX_ROWS = 100_000
MAX_FILES = 64
MAX_BYTES = 32 * 1024 * 1024
FIELDS = ("fecha", "facturacion_neta", "margen_bruto")
# One Gold row is one day, store and category (retailsur_pipeline.ipynb, gold_facturacion_diaria).
GRAIN = ("fecha", "id_tienda", "categoria")
COVERAGE = "completitud_pct"
SEMANTIC_FIELDS = (*FIELDS, "id_tienda", "nombre_tienda", "categoria", COVERAGE)
# The table has no single-column key, so the reader joins the documented grain into one.
ROW_KEY = "gold_row_key"


class LiveGoldUnavailable(Exception):
    """Sanitized, operator-actionable limitation."""


def unavailable(status: str, message: str) -> dict[str, Any]:
    return {"status": status, "source": TABLE, "message": message,
            "provenance": "live_azure", "delta_version": None}


def _validate_paths(paths: list[str]) -> None:
    for raw in paths:
        path = unquote(raw)
        if not re.fullmatch(r"[A-Za-z0-9_./=+-]+\.parquet", path):
            raise LiveGoldUnavailable("Unsupported Delta file path.")
        if any(part in {"", ".", ".."} for part in path.split("/")):
            raise LiveGoldUnavailable("Delta file escapes the authorized table.")


def _checked_schema(table: Any) -> Any:
    import pyarrow as pa

    schema = pa.schema(table.schema().to_arrow())
    if any(field not in schema.names for field in FIELDS):
        raise LiveGoldUnavailable("Required Gold columns are missing.")
    if not pa.types.is_date(schema.field("fecha").type):
        raise LiveGoldUnavailable("Unexpected Gold date type.")
    for name in FIELDS[1:]:
        typ = schema.field(name).type
        if not (pa.types.is_decimal(typ) or pa.types.is_integer(typ)):
            raise LiveGoldUnavailable("Expected exact numeric Gold measures.")
    return schema


def describe(table: Any) -> list[dict[str, str]]:
    """Approved columns that the table really has, read from Delta metadata only."""
    import pyarrow as pa

    schema = _checked_schema(table)

    def kind(typ: Any) -> str:
        if pa.types.is_date(typ):
            return "date"
        if pa.types.is_integer(typ):
            return "integer"
        if pa.types.is_decimal(typ) or pa.types.is_floating(typ):
            return "decimal"
        return "string" if pa.types.is_string(typ) or pa.types.is_large_string(typ) else "unknown"

    columns = [{"name": name, "type": kind(schema.field(name).type)} for name in SEMANTIC_FIELDS if name in schema.names]
    if all(name in schema.names for name in GRAIN):
        columns.insert(0, {"name": ROW_KEY, "type": "string"})
    return columns


def read_rows(table: Any, *, fields: tuple[str, ...] = SEMANTIC_FIELDS, max_rows: int = MAX_ROWS) -> dict[str, Any]:
    """Resolve active files from a pinned Delta snapshot, then scan only approved columns."""
    import pyarrow as pa

    # Arrow C stream conversion handles delta-rs's arro3 action table.
    actions = pa.table(table.get_add_actions())
    if actions.num_rows > MAX_FILES:
        raise LiveGoldUnavailable("Delta snapshot exceeds the file budget.")
    if actions.num_rows:
        _validate_paths(actions.column("path").to_pylist())
        sizes = actions.column("size_bytes").to_pylist()
        if any(n is None or n < 0 for n in sizes) or sum(sizes) > MAX_BYTES:
            raise LiveGoldUnavailable("Delta snapshot exceeds the compressed-byte budget.")
        # Refuse unknown cardinality; never return a partial aggregate.
        if "num_records" not in actions.column_names:
            raise LiveGoldUnavailable("Delta row-count statistics are unavailable.")
        counts = actions.column("num_records").to_pylist()
        if any(n is None or n < 0 for n in counts) or sum(counts) > max_rows:
            raise LiveGoldUnavailable("Delta snapshot exceeds the row budget or has unknown row counts.")

    present = [name for name in fields if name in _checked_schema(table).names]
    records: list[dict[str, Any]] = []
    # DataFusion is the Delta-native reader: it applies deletion vectors
    # and column mapping rather than reading raw physical Parquet rows.
    with pa.RecordBatchReader.from_stream(table.scan(columns=present)) as reader:
        if any(name not in reader.schema.names for name in present):
            raise LiveGoldUnavailable("Delta scan returned unexpected columns.")
        for batch in reader:
            if len(records) + batch.num_rows > max_rows:
                raise LiveGoldUnavailable("Delta scan exceeds the row budget.")
            records.extend(batch.to_pylist())
    if all(name in present for name in GRAIN):
        for row in records:
            row[ROW_KEY] = "|".join(str(row[name]) for name in GRAIN)
    return {
        "records": records,
        "source_version": str(table.version()),
        "file_count": actions.num_rows,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "coverage": _coverage(records, COVERAGE in present),
    }


def _coverage(records: list[dict[str, Any]], has_completeness: bool) -> dict[str, Any]:
    days = {row["fecha"] for row in records if row["fecha"] is not None}
    coverage: dict[str, Any] = {
        "date_from": min(days).isoformat() if days else None,
        "date_to": max(days).isoformat() if days else None,
        "recorded_days": len(days),
    }
    if has_completeness:
        incomplete = {row["fecha"] for row in records if row[COVERAGE] is None or row[COVERAGE] < 100}
        coverage["incomplete_days"] = len(incomplete - {None})
        coverage["incomplete_dates"] = [item.isoformat() for item in sorted(incomplete - {None})]
    return coverage


def summarize_snapshot(table: Any, *, max_rows: int = MAX_ROWS) -> dict[str, Any]:
    snapshot = read_rows(table, fields=FIELDS, max_rows=max_rows)
    records = snapshot["records"]
    totals: list[str | None] = []
    with localcontext() as ctx:
        ctx.prec = 76
        for name in FIELDS[1:]:
            values = [row[name] for row in records]
            withheld = not values or any(value is None for value in values)
            totals.append(None if withheld else str(sum((Decimal(value) for value in values), Decimal(0))))
    return {
        "status": "ok" if records else "empty",
        "source": TABLE,
        "provenance": "live_azure",
        "delta_version": table.version(),
        "observed_at": snapshot["observed_at"],
        "row_count": len(records),
        "file_count": snapshot["file_count"],
        "date_from": snapshot["coverage"]["date_from"],
        "date_to": snapshot["coverage"]["date_to"],
        "recorded_net_revenue": totals[0],
        "recorded_gross_margin": totals[1],
        "currency": "EUR",
        "warnings": [
            "Academic RetailSur data. These are recorded amounts, not proof of complete coverage or real-time ingestion.",
            *(["A financial measure contains nulls; its total is withheld."] if records and None in totals else []),
        ],
    }


@contextmanager
def azure_table(account: str, *, timeout: float = 30) -> Iterator[Any]:
    """Authenticate with the actual container identity; no keys, SAS or CLI fallback."""
    from azure.identity import ManagedIdentityCredential
    from deltalake import DeltaTable

    if not re.fullmatch(r"[a-z0-9]{3,24}", account):
        raise LiveGoldUnavailable("Invalid storage account configuration.")
    uri = f"abfss://{CONTAINER}@{account}.dfs.core.windows.net/{PREFIX}/"
    with ManagedIdentityCredential() as credential:
        token = credential.get_token("https://storage.azure.com/.default").token
        yield DeltaTable(uri, storage_options={
            "account_name": account, "bearer_token": token, "timeout": f"{max(1, int(timeout))}s", "connect_timeout": "10s"})


def read_azure_gold(account: str, *, max_rows: int = MAX_ROWS) -> dict[str, Any]:
    with azure_table(account) as table:
        return summarize_snapshot(table, max_rows=max_rows)
