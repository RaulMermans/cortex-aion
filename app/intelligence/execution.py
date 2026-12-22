"""Bounded local aggregation. No SQL and no user-supplied expressions."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from app.compare import cell_key, parse_decimal, parse_source_date
from app.integrations.access import BLOCKED_CODES

ISO_WEEK_NOTE = "Week buckets use ISO weeks (Monday start) from the source calendar date. No timezone conversion is applied."

UNAVAILABLE_STATUSES = {
    "provider_unavailable",
    "missing_dataset",
    "unpublished",
    "unverified_mapping",
    "invalid_metric",
    "filter_incompatible",
    "limit_exceeded",
}
MODE_BY_PROVENANCE = {
    "verified_live": "live",
    "synthetic_demo": "synthetic",
    "historical_documented": "historical",
    "authorized_local_upload": "uploaded",
}


def execution_mode(status: str, provenance_kind: str | None, reason_code: str | None = None) -> str:
    if status == "incomplete_definition":
        return "definition_only"
    if status in UNAVAILABLE_STATUSES:
        return "blocked" if reason_code in BLOCKED_CODES else "unavailable"
    return MODE_BY_PROVENANCE.get(provenance_kind or "", "unavailable")


def time_bucket(value: date, granularity: str) -> tuple[str, str]:
    if granularity == "day":
        key = value.isoformat()
        return key, key
    if granularity == "week":
        iso = value.isocalendar()
        key = f"{iso.year}-W{iso.week:02d}"
        return key, f"Week {iso.week}, {iso.year}"
    key = f"{value.year:04d}-{value.month:02d}"
    return key, f"{value.strftime('%B')} {value.year}"


def aggregate_group(
    rows: list[dict[str, Any]],
    *,
    aggregation: str,
    measure_name: str | None,
    null_treatment: str,
    monetary: bool,
) -> tuple[Optional[Decimal], int, int, int]:
    """Returns (value, matching_row_count, evaluated_count, null_or_malformed_count)."""
    matching = len(rows)
    if aggregation == "count":
        return Decimal(matching), matching, matching, 0
    values: list[Decimal | str] = []
    nulls = 0
    for row in rows:
        raw = row.get(measure_name) if measure_name else None
        if aggregation == "count_distinct":
            key = cell_key(raw)
            if key is None:
                nulls += 1
                continue
            values.append(key)
            continue
        parsed = parse_decimal(raw)
        if parsed is None:
            nulls += 1
            if null_treatment == "treat_as_zero":
                values.append(Decimal("0"))
            continue
        values.append(parsed)
    evaluated = len(values)
    if aggregation == "count_distinct":
        distinct = {item for item in values}
        return Decimal(len(distinct)), matching, evaluated, nulls
    numbers = [item for item in values if isinstance(item, Decimal)]
    if aggregation == "sum":
        if not numbers and matching == 0:
            return Decimal("0"), 0, 0, 0
        return (sum(numbers, Decimal("0")) if numbers else Decimal("0")), matching, evaluated, nulls
    if aggregation == "average":
        if not numbers:
            return None, matching, evaluated, nulls
        total = sum(numbers, Decimal("0"))
        return total / Decimal(len(numbers)), matching, evaluated, nulls
    if aggregation == "min":
        if not numbers:
            return None, matching, evaluated, nulls
        return min(numbers), matching, evaluated, nulls
    if aggregation == "max":
        if not numbers:
            return None, matching, evaluated, nulls
        return max(numbers), matching, evaluated, nulls
    raise ValueError(f"Unsupported aggregation: {aggregation}")


def format_value(value: Optional[Decimal], *, aggregation: str, monetary: bool) -> Optional[str]:
    if value is None:
        return None
    if aggregation in {"count", "count_distinct"}:
        return str(int(value))
    if monetary and aggregation != "average":
        return format(value.quantize(Decimal("0.01")), "f")
    if aggregation == "average":
        quantized = value.quantize(Decimal("0.0001"))
        text = format(quantized, "f").rstrip("0").rstrip(".")
        return text or "0"
    return format(value, "f")


def in_date_range(value: Any, date_from: date | None, date_to: date | None) -> bool:
    parsed = parse_source_date(value)
    if parsed is None:
        return False
    if date_from and parsed < date_from:
        return False
    if date_to and parsed > date_to:
        return False
    return True
