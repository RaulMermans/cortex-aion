"""Deterministic structural profiling for bounded local datasets."""
from __future__ import annotations

from datetime import datetime, timezone
from statistics import mean, median
from typing import Any, Optional

from app.datasets.inspection import _parse_decimal, value_histogram
from app.datasets.models import Classification

IDENTIFYING_CLASSIFICATIONS = {"confidential", "restricted"}


def profile_records(
    records: list[dict[str, Any]],
    columns: list[dict[str, Any]],
    *,
    size_bytes: Optional[int],
    classification: Classification,
    version_id: str,
) -> dict[str, Any]:
    row_count = len(records)
    column_count = len(columns)
    missing = 0
    column_profiles: list[dict[str, Any]] = []
    for column in columns:
        name = column["name"]
        values = [row.get(name) for row in records]
        null_count = sum(1 for item in values if _is_missing(item))
        missing += null_count
        non_null = [item for item in values if not _is_missing(item)]
        distinct = len({_canonical(item) for item in non_null})
        inferred = column.get("inferred_type")
        potential = bool(column.get("potential_identifier"))
        suppress = potential or classification in IDENTIFYING_CLASSIFICATIONS
        numeric = [_parse_decimal(item) for item in non_null] if inferred in {"integer", "decimal"} else []
        numeric_ok = [item for item in numeric if item is not None]
        stats: dict[str, Any] = {
            "column": name,
            "inferred_type": inferred,
            "non_null_count": len(non_null),
            "null_count": null_count,
            "null_percentage": _ratio(null_count, row_count),
            "distinct_count": distinct,
            "potential_identifier": potential,
            "statistics_kind": "exact",
            "minimum": None,
            "maximum": None,
            "mean": None,
            "median": None,
            "common_values": None,
        }
        if inferred in {"integer", "decimal"} and numeric_ok:
            stats["minimum"] = min(numeric_ok)
            stats["maximum"] = max(numeric_ok)
            stats["mean"] = mean(numeric_ok)
            stats["median"] = median(numeric_ok)
        elif inferred in {"string", "date", "timestamp"} and non_null:
            as_text = [_canonical(item) for item in non_null]
            stats["minimum"] = min(as_text)
            stats["maximum"] = max(as_text)
        if suppress:
            stats["common_values"] = None
            stats["common_values_suppressed"] = True
            stats["suppression_reason"] = (
                "Potential identifier or restricted classification; values are not listed."
            )
        else:
            stats["common_values"] = value_histogram(non_null)
            stats["common_values_suppressed"] = False
        column_profiles.append(stats)
    tuples = [tuple(_canonical(row.get(col["name"])) for col in columns) for row in records]
    unique_rows = len(set(tuples))
    duplicate_row_count = row_count - unique_rows
    return {
        "status": "complete",
        "scope": "full",
        "statistics_kind": "exact",
        "computed_at": datetime.now(timezone.utc).isoformat(),
        "version_id": version_id,
        "row_count": row_count,
        "column_count": column_count,
        "size_bytes": size_bytes,
        "missing_value_count": missing,
        "duplicate_row_count": duplicate_row_count,
        "notes": (
            "Structural observations only. Duplicates and nulls are not business errors. "
            "Percentages use the dataset row count as the denominator."
        ),
        "columns": column_profiles,
    }


def unavailable_profile(*, reason: str, version_id: str, status: str = "unavailable") -> dict[str, Any]:
    return {
        "status": status,
        "scope": "none",
        "statistics_kind": "unavailable",
        "computed_at": None,
        "version_id": version_id,
        "row_count": None,
        "column_count": None,
        "size_bytes": None,
        "missing_value_count": None,
        "duplicate_row_count": None,
        "notes": reason,
        "columns": [],
    }


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _canonical(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _ratio(part: int, whole: int) -> Optional[float]:
    if whole == 0:
        return None
    return part / whole
