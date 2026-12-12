"""Bounded, application-controlled tabular preview. No untrusted SQL."""
from __future__ import annotations

from typing import Any, Optional

from app.compare import apply_typed_filter
from app.config import Settings
from app.datasets.errors import InvalidFilterError
from app.datasets.inspection import _parse_date, _parse_decimal, _parse_int, _parse_timestamp, type_supports_operator
from app.datasets.models import FilterOperator


def preview_records(
    records: list[dict[str, Any]],
    columns: list[dict[str, Any]],
    *,
    settings: Settings,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    sort_by: str | None = None,
    sort_dir: str = "asc",
    filters: list[dict[str, Any]] | None = None,
    selected_columns: list[str] | None = None,
) -> dict[str, Any]:
    if page < 1:
        raise InvalidFilterError("page must be >= 1.")
    if page_size < 1 or page_size > settings.max_preview_page:
        raise InvalidFilterError(f"page_size must be between 1 and {settings.max_preview_page}.")
    column_by_name = {item["name"]: item for item in columns}
    names = [item["name"] for item in columns]
    if selected_columns:
        unknown = [item for item in selected_columns if item not in column_by_name]
        if unknown:
            raise InvalidFilterError(f"Unknown column in selection: {unknown[0]}.")
        visible = selected_columns
    else:
        visible = names
    filtered = list(records)
    if search:
        needle = search.strip().lower()
        filtered = [
            row
            for row in filtered
            if any(needle in str(row.get(name, "")).lower() for name in names)
        ]
    for rule in filters or []:
        filtered = [row for row in filtered if _matches(row, rule, column_by_name)]
    if sort_by:
        if sort_by not in column_by_name:
            raise InvalidFilterError(f"Unknown sort column: {sort_by}.")
        reverse = sort_dir == "desc"
        inferred = column_by_name[sort_by]["inferred_type"]

        def key(row: dict[str, Any]) -> tuple[int, Any]:
            value = row.get(sort_by)
            if value is None or (isinstance(value, str) and value.strip() == ""):
                return (1, "")
            return (0, _sort_value(value, inferred))

        filtered.sort(key=key, reverse=reverse)
    total = len(filtered)
    start = (page - 1) * page_size
    page_rows = filtered[start : start + page_size]
    return {
        "page": page,
        "page_size": page_size,
        "total_rows": total,
        "source_row_count": len(records),
        "columns": visible,
        "rows": [{key: row.get(key) for key in visible} for row in page_rows],
    }


def _matches(row: dict[str, Any], rule: dict[str, Any], columns: dict[str, dict[str, Any]]) -> bool:
    column = rule.get("column")
    operator: FilterOperator = rule.get("operator")
    if column not in columns:
        raise InvalidFilterError(f"Unknown filter column: {column}.")
    inferred = columns[column]["inferred_type"]
    if not type_supports_operator(inferred, operator):
        raise InvalidFilterError(f"Operator '{operator}' is not valid for type '{inferred}'.")
    value = row.get(column)
    expected = rule.get("value")
    if operator in {"contains", "gt", "gte", "lt", "lte"} and expected is None:
        raise InvalidFilterError(f"Operator '{operator}' requires a value.")
    return apply_typed_filter(value, operator, expected, inferred_type=inferred)


def _sort_value(value: Any, inferred: str) -> Any:
    if inferred == "integer":
        parsed = _parse_int(value)
        return parsed if parsed is not None else str(value)
    if inferred == "decimal":
        parsed = _parse_decimal(value)
        return parsed if parsed is not None else str(value)
    if inferred == "date":
        parsed = _parse_date(value)
        return parsed.isoformat() if parsed is not None else str(value)
    if inferred == "timestamp":
        parsed = _parse_timestamp(value)
        return parsed.isoformat() if parsed is not None else str(value)
    return str(value).lower()
