"""Validated identifiers for bounded semantic SQL. Arbitrary SQL is rejected."""
from __future__ import annotations

import re
from typing import Any

from app.compare import value_kind
from app.integrations.schemas import SemanticQuerySpec

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
AGGREGATIONS = {"count", "count_distinct", "sum", "average", "min", "max"}
PARAMETER_TYPES = {
    "text": "STRING",
    "integer": "BIGINT",
    "decimal": "DECIMAL(38,10)",
    "boolean": "BOOLEAN",
    "date": "DATE",
    "timestamp": "TIMESTAMP",
}
ORDERED = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<="}
SORTS = {"value_desc": "value DESC", "value_asc": "value ASC", "key_desc": "group_key DESC", "key_asc": "group_key ASC"}


def require_ident(value: str, *, field: str = "identifier") -> str:
    if not value or not IDENT.match(value):
        raise ValueError(f"Invalid {field}")
    return value


def qualify_table(catalog: str, schema: str, table: str) -> str:
    return ".".join(require_ident(part) for part in (catalog, schema, table))


def quote_ident(value: str) -> str:
    return f"`{require_ident(value)}`"


def _text(column: str) -> str:
    """Blank text counts as missing, as in the local engine."""
    return f"NULLIF(TRIM(CAST({column} AS STRING)), '')"


def semantic_select(*, catalog: str, schema: str, table: str, spec: SemanticQuerySpec, max_groups: int) -> tuple[str, list[dict[str, Any]]]:
    """One statement for the total and its groups, with the same null, date and currency rules as the local engine.

    Columns: is_total, group_key, value, matching, measured, currencies, currency, currency_rows.
    """
    if spec.aggregation not in AGGREGATIONS:
        raise ValueError("Unsupported aggregation")
    parameters: list[dict[str, Any]] = []

    def bind(value: Any, kind: str) -> str:
        name = f"p{len(parameters)}"
        text = str(value).lower() if isinstance(value, bool) else str(value).strip()
        parameters.append({"name": name, "value": text, "type": PARAMETER_TYPES[kind]})
        return f":{name}"

    where: list[str] = []
    for item in spec.filters:
        column, operator, value = quote_ident(item["column"]), item["operator"], item.get("value")
        kind = value_kind(semantic_type=item.get("semantic_type"))
        target = _text(column) if kind == "text" else f"CAST({column} AS DATE)" if kind == "date" else column
        if operator == "is_null":
            where.append(f"{target} IS NULL")
        elif operator == "is_not_null":
            where.append(f"{target} IS NOT NULL")
        elif value is None:
            raise ValueError("Filter value is required")
        elif operator == "contains":
            where.append(f"INSTR(LOWER({_text(column)}), LOWER({bind(value, 'text')})) > 0")
        elif operator in {"eq", "neq"}:
            where.append(f"{target} {'=' if operator == 'eq' else '<>'} {bind(value, kind)}")
        elif operator in ORDERED and kind not in {"text", "boolean"}:
            where.append(f"{target} {ORDERED[operator]} {bind(value, kind)}")
        else:
            raise ValueError("Unsupported filter operator")
    if spec.date_column:
        day = f"CAST({quote_ident(spec.date_column)} AS DATE)"
        if spec.date_from:
            where.append(f"{day} >= {bind(spec.date_from, 'date')}")
        if spec.date_to:
            where.append(f"{day} <= {bind(spec.date_to, 'date')}")

    group = "CAST(NULL AS STRING)"
    if spec.time_granularity:
        if spec.time_granularity not in {"day", "week", "month"} or not spec.date_column:
            raise ValueError("Unsupported time grouping")
        day = f"CAST({quote_ident(spec.date_column)} AS DATE)"
        group = f"CAST(CAST(DATE_TRUNC('{spec.time_granularity.upper()}', {day}) AS DATE) AS STRING)"
    elif spec.group_by_columns:
        group = f"COALESCE({_text(quote_ident(spec.group_by_columns[0]))}, '(null)')"

    if spec.aggregation == "count":
        measure, value_sql, measured = "1", "COUNT(*)", "COUNT(*)"
    else:
        column = quote_ident(spec.measure_column or "")
        measure = _text(column) if spec.aggregation == "count_distinct" else column
        if spec.null_treatment == "treat_as_zero" and spec.aggregation != "count_distinct":
            measure = f"COALESCE({column}, 0)"
        value_sql = {
            "count_distinct": "COUNT(DISTINCT measure)",
            "sum": "COALESCE(SUM(measure), 0)",
            "average": "AVG(measure)",
            "min": "MIN(measure)",
            "max": "MAX(measure)",
        }[spec.aggregation]
        measured = "COUNT(measure)"
    currency = _text(quote_ident(spec.currency_column)) if spec.currency_column else "CAST(NULL AS STRING)"

    source = f"SELECT {group} AS group_key, {measure} AS measure, {currency} AS currency FROM "
    source += ".".join(quote_ident(part) for part in (catalog, schema, table))
    if where:
        source += " WHERE " + " AND ".join(where)
    order = SORTS[spec.sort or ("key_asc" if spec.time_granularity else "value_desc")]
    return (
        f"SELECT GROUPING(group_key) AS is_total, group_key, {value_sql} AS value, COUNT(*) AS matching, "
        f"{measured} AS measured, COUNT(DISTINCT currency) AS currencies, MIN(currency) AS currency, "
        f"COUNT(currency) AS currency_rows FROM ({source}) AS qualifying "
        f"GROUP BY GROUPING SETS ((), (group_key)) ORDER BY is_total DESC, {order}, group_key "
        f"LIMIT {int(max_groups) + 2}"  # the total, and one extra group that reveals truncation
    ), parameters
