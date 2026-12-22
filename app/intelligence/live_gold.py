"""Read-only, bounded first live source. Never substitute fixtures or raw Parquet globs."""
from __future__ import annotations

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


def summarize_snapshot(table: Any, *, max_rows: int = MAX_ROWS) -> dict[str, Any]:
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

    # DataFusion is the Delta-native reader: it applies deletion vectors
    # and column mapping rather than reading raw physical Parquet rows.
    schema = pa.schema(table.schema().to_arrow())
    if any(field not in schema.names for field in FIELDS):
        raise LiveGoldUnavailable("Required Gold columns are missing.")
    if not pa.types.is_date(schema.field("fecha").type):
        raise LiveGoldUnavailable("Unexpected Gold date type.")
    for name in FIELDS[1:]:
        typ = schema.field(name).type
        if not (pa.types.is_decimal(typ) or pa.types.is_integer(typ)):
            raise LiveGoldUnavailable("Expected exact numeric Gold measures.")
    rows = 0
    totals = [Decimal(0), Decimal(0)]
    null_counts = [0, 0]
    earliest = latest = None
    with pa.RecordBatchReader.from_stream(table.scan(columns=list(FIELDS))) as reader, localcontext() as ctx:
        ctx.prec = 76
        indices = [reader.schema.get_field_index(name) for name in FIELDS]
        if any(index < 0 for index in indices):
            raise LiveGoldUnavailable("Delta scan returned unexpected columns.")
        for batch in reader:
            rows += batch.num_rows
            if rows > max_rows:
                raise LiveGoldUnavailable("Delta scan exceeds the row budget.")
            for value in batch.column(indices[0]).to_pylist():
                if value is not None:
                    earliest = value if earliest is None else min(earliest, value)
                    latest = value if latest is None else max(latest, value)
            for i in range(2):
                for value in batch.column(indices[i + 1]).to_pylist():
                    if value is None:
                        null_counts[i] += 1
                    else:
                        totals[i] += Decimal(value)
    return {
        "status": "ok" if rows else "empty",
        "source": TABLE,
        "provenance": "live_azure",
        "delta_version": table.version(),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "row_count": rows,
        "file_count": actions.num_rows,
        "date_from": earliest.isoformat() if earliest is not None else None,
        "date_to": latest.isoformat() if latest is not None else None,
        "recorded_net_revenue": str(totals[0]) if rows and not null_counts[0] else None,
        "recorded_gross_margin": str(totals[1]) if rows and not null_counts[1] else None,
        "currency": "EUR",
        "warnings": [
            "Academic RetailSur data. These are recorded amounts, not proof of complete coverage or real-time ingestion.",
            *([ "A financial measure contains nulls; its total is withheld." ] if any(null_counts) else []),
        ],
    }


def read_azure_gold(account: str, *, max_rows: int = MAX_ROWS) -> dict[str, Any]:
    """Authenticate with the actual container identity; no keys, SAS or CLI fallback."""
    from azure.identity import ManagedIdentityCredential
    from deltalake import DeltaTable

    if not re.fullmatch(r"[a-z0-9]{3,24}", account):
        raise LiveGoldUnavailable("Invalid storage account configuration.")
    uri = f"abfss://{CONTAINER}@{account}.dfs.core.windows.net/{PREFIX}/"
    with ManagedIdentityCredential() as credential:
        token = credential.get_token("https://storage.azure.com/.default").token
        table = DeltaTable(uri, storage_options={
            "account_name": account, "bearer_token": token, "timeout": "30s", "connect_timeout": "10s"})
        return summarize_snapshot(table, max_rows=max_rows)
