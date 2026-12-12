"""Ontology domain constants. HTTP models live in schemas.py."""
from __future__ import annotations

from typing import Literal

SemanticType = Literal[
    "identifier",
    "text",
    "integer",
    "decimal",
    "boolean",
    "date",
    "timestamp",
    "currency_amount",
    "currency_code",
    "category",
    "percentage",
]
Cardinality = Literal["one_to_one", "one_to_many", "many_to_one"]
Aggregation = Literal["count", "count_distinct", "sum", "average", "min", "max"]
EntityStatus = Literal["active", "archived"]
MetricLifecycle = Literal["draft", "active", "archived"]
MappingStatus = Literal["validated", "draft", "needs_review", "invalid", "unavailable_for_validation"]
CheckStatus = Literal["pass", "fail", "not_evaluated", "unavailable"]
CheckScope = Literal["structural", "mapping", "data"]
Severity = Literal["info", "warning", "error"]
NullTreatment = Literal["skip", "treat_as_zero"]
FilterOperator = Literal["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"]

NUMERIC_SEMANTIC = frozenset({"integer", "decimal", "currency_amount", "percentage"})
IDENTIFIER_COMPATIBLE = frozenset({"string", "integer"})
SEMANTIC_TO_PHYSICAL: dict[str, frozenset[str]] = {
    "identifier": frozenset({"string", "integer"}),
    "text": frozenset({"string"}),
    "integer": frozenset({"integer"}),
    "decimal": frozenset({"decimal", "integer"}),
    "boolean": frozenset({"boolean"}),
    "date": frozenset({"date", "timestamp"}),
    "timestamp": frozenset({"timestamp", "date"}),
    "currency_amount": frozenset({"decimal", "integer"}),
    "currency_code": frozenset({"string"}),
    "category": frozenset({"string", "integer"}),
    "percentage": frozenset({"decimal", "integer"}),
}

CONSUMPTION_NOTE = (
    "Future analytics and Microsoft Foundry tools must consume a selected published revision, "
    "not the mutable working draft."
)
