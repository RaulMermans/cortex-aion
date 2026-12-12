"""Typed comparison used by ontology validation and bounded analytics.

Date and timestamp values are compared as parsed calendar values from the source
text. No workspace timezone is invented. Ordered numeric comparisons use Decimal.
"""
from __future__ import annotations

import math
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from app.datasets.inspection import _parse_bool, _parse_date, _parse_int, _parse_timestamp

SEMANTIC_KIND = {
    "identifier": "text",
    "text": "text",
    "category": "text",
    "currency_code": "text",
    "integer": "integer",
    "decimal": "decimal",
    "currency_amount": "decimal",
    "percentage": "decimal",
    "boolean": "boolean",
    "date": "date",
    "timestamp": "timestamp",
}

INFERRED_KIND = {
    "string": "text",
    "integer": "integer",
    "decimal": "decimal",
    "boolean": "boolean",
    "date": "date",
    "timestamp": "timestamp",
    "unknown": "text",
    "null": "text",
}


def value_kind(*, semantic_type: str | None = None, inferred_type: str | None = None) -> str:
    if semantic_type:
        return SEMANTIC_KIND.get(semantic_type, "text")
    if inferred_type:
        return INFERRED_KIND.get(inferred_type, "text")
    return "text"


def cell_key(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def parse_decimal(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        parsed = Decimal(str(value))
        return parsed if parsed.is_finite() else None
    text = str(value).strip().replace(" ", "").replace(",", ".")
    if not text:
        return None
    try:
        parsed = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    return parsed if parsed.is_finite() else None


def apply_typed_filter(
    value: Any,
    operator: str,
    expected: Any,
    *,
    semantic_type: str | None = None,
    inferred_type: str | None = None,
) -> bool:
    kind = value_kind(semantic_type=semantic_type, inferred_type=inferred_type)
    missing = cell_key(value) is None
    if operator == "is_null":
        return missing
    if operator == "is_not_null":
        return not missing
    if missing:
        return False
    if operator == "contains":
        if expected is None:
            return False
        return str(expected).lower() in str(value).lower()
    if operator in {"eq", "neq"}:
        equal = values_equal(value, expected, kind)
        return equal if operator == "eq" else not equal
    left = _ordered(value, kind)
    right = _ordered(expected, kind)
    if left is None or right is None:
        return False
    if operator == "gt":
        return left > right
    if operator == "gte":
        return left >= right
    if operator == "lt":
        return left < right
    if operator == "lte":
        return left <= right
    return False


def values_equal(left: Any, right: Any, kind: str) -> bool:
    """Equality for filters and grouping. Decimals compare numerically; identifiers stay textual."""
    if kind in {"decimal", "integer"}:
        ordered_left = _ordered(left, kind)
        ordered_right = _ordered(right, kind)
        if ordered_left is not None and ordered_right is not None:
            return ordered_left == ordered_right
    return _canonical(left, kind) == _canonical(right, kind)


def sort_tuple(value: Any, *, semantic_type: str | None = None, inferred_type: str | None = None) -> tuple[int, Any]:
    kind = value_kind(semantic_type=semantic_type, inferred_type=inferred_type)
    if cell_key(value) is None:
        return (1, "")
    ordered = _ordered(value, kind)
    if ordered is not None:
        return (0, ordered)
    return (0, _canonical(value, kind))


def _canonical(value: Any, kind: str) -> str:
    if kind == "integer":
        parsed = _parse_int(value)
        return str(parsed) if parsed is not None else str(value).strip()
    if kind == "decimal":
        parsed = parse_decimal(value)
        if parsed is None:
            return str(value).strip()
        return format(parsed.normalize(), "f")
    if kind == "boolean":
        parsed = _parse_bool(value)
        if parsed is None:
            return str(value).strip().lower()
        return "true" if parsed else "false"
    if kind == "date":
        parsed = _parse_date(value)
        return parsed.isoformat() if parsed is not None else str(value).strip()
    if kind == "timestamp":
        parsed = _as_timestamp(value)
        return parsed.isoformat() if parsed is not None else str(value).strip()
    return str(value).strip()


def _ordered(value: Any, kind: str) -> Any:
    if kind == "integer":
        return _parse_int(value)
    if kind == "decimal":
        return parse_decimal(value)
    if kind == "date":
        parsed_date = _parse_date(value)
        if parsed_date is not None:
            return parsed_date
        parsed_ts = _as_timestamp(value)
        return parsed_ts.date() if parsed_ts is not None else None
    if kind == "timestamp":
        return _as_timestamp(value)
    return None


def _as_timestamp(value: Any) -> Optional[datetime]:
    parsed = _parse_timestamp(value)
    if parsed is not None:
        return parsed
    as_date = _parse_date(value)
    if as_date is None:
        return None
    return datetime(as_date.year, as_date.month, as_date.day)


def parse_source_date(value: Any) -> Optional[date]:
    parsed = _parse_date(value)
    if parsed is not None:
        return parsed
    stamp = _as_timestamp(value)
    return stamp.date() if stamp is not None else None
