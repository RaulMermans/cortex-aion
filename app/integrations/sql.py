"""Validated identifiers for bounded semantic SQL. Arbitrary SQL is rejected."""
from __future__ import annotations

import re
from typing import Any

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
AGGREGATIONS = {"count", "count_distinct", "sum", "average", "min", "max"}


def require_ident(value: str, *, field: str = "identifier") -> str:
    if not value or not IDENT.match(value):
        raise ValueError(f"Invalid {field}")
    return value


def qualify_table(catalog: str, schema: str, table: str) -> str:
    return ".".join(require_ident(part) for part in (catalog, schema, table))


def quote_ident(value: str) -> str:
    return f"`{require_ident(value)}`"


def semantic_select(
    *,
    catalog: str,
    schema: str,
    table: str,
    aggregation: str,
    measure: str | None,
    filters: list[tuple[str, str, Any]],
    group_by: list[str],
    date_column: str | None,
    date_from: str | None,
    date_to: str | None,
    max_rows: int,
) -> tuple[str, list[Any]]:
    if aggregation not in AGGREGATIONS:
        raise ValueError("Unsupported aggregation")
    table_sql = ".".join(quote_ident(part) for part in (catalog, schema, table))
    params: list[Any] = []
    if aggregation == "count":
        measure_sql = "COUNT(*)"
    elif aggregation == "count_distinct":
        measure_sql = f"COUNT(DISTINCT {quote_ident(measure or '')})"
    elif aggregation == "average":
        measure_sql = f"AVG({quote_ident(measure or '')})"
    else:
        measure_sql = f"{aggregation.upper()}({quote_ident(measure or '')})"
    select_parts = [f"{measure_sql} AS metric_value"]
    group_sql = []
    for column in group_by:
        ident = quote_ident(column)
        select_parts.append(ident)
        group_sql.append(ident)
    where: list[str] = []
    for column, operator, value in filters:
        col = quote_ident(column)
        if operator == "is_null":
            where.append(f"{col} IS NULL")
        elif operator == "is_not_null":
            where.append(f"{col} IS NOT NULL")
        elif operator == "eq":
            where.append(f"{col} = ?")
            params.append(value)
        elif operator == "neq":
            where.append(f"{col} <> ?")
            params.append(value)
        elif operator in {"gt", "gte", "lt", "lte"}:
            token = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<="}[operator]
            where.append(f"{col} {token} ?")
            params.append(value)
        else:
            raise ValueError("Unsupported filter operator")
    if date_column:
        col = quote_ident(date_column)
        if date_from:
            where.append(f"{col} >= ?")
            params.append(date_from)
        if date_to:
            where.append(f"{col} <= ?")
            params.append(date_to)
    sql = f"SELECT {', '.join(select_parts)} FROM {table_sql}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if group_sql:
        sql += " GROUP BY " + ", ".join(group_sql)
    sql += f" LIMIT {int(max_rows)}"
    return sql, params
