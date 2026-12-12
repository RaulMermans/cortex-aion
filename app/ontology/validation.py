from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from app.db.models import utcnow
from app.ontology.models import IDENTIFIER_COMPATIBLE, NUMERIC_SEMANTIC, SEMANTIC_TO_PHYSICAL
from app.ontology.schemas import ValidationFinding

NUMERIC_OPERATORS = {"gt", "gte", "lt", "lte"}
TEXT_OPERATORS = {"contains"}


def finding(
    *,
    scope: str,
    status: str,
    severity: str,
    message: str,
    entity_type_id: str | None = None,
    relationship_id: str | None = None,
    metric_id: str | None = None,
    dataset_version_id: str | None = None,
    counts: dict[str, int] | None = None,
    evaluated_at: datetime | None = None,
) -> ValidationFinding:
    return ValidationFinding(
        scope=scope,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        severity=severity,  # type: ignore[arg-type]
        message=message,
        entity_type_id=entity_type_id,
        relationship_id=relationship_id,
        metric_id=metric_id,
        dataset_version_id=dataset_version_id,
        counts=counts or {},
        evaluated_at=evaluated_at or utcnow(),
    )


def semantic_compatible(semantic_type: str, inferred_type: str) -> bool:
    if inferred_type in {"unknown", "null"}:
        return True
    allowed = SEMANTIC_TO_PHYSICAL.get(semantic_type, frozenset())
    return inferred_type in allowed


def identity_compatible(inferred_type: str) -> bool:
    return inferred_type in IDENTIFIER_COMPATIBLE


def cell_key(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def apply_filter(value: Any, operator: str, expected: Any) -> bool:
    if operator == "is_null":
        return cell_key(value) is None
    if operator == "is_not_null":
        return cell_key(value) is not None
    left = cell_key(value)
    if left is None:
        return False
    if operator == "eq":
        return left == str(expected)
    if operator == "neq":
        return left != str(expected)
    if operator == "contains":
        return str(expected).lower() in left.lower()
    try:
        numeric_left = float(left)
        numeric_right = float(expected)
    except (TypeError, ValueError):
        return False
    if operator == "gt":
        return numeric_left > numeric_right
    if operator == "gte":
        return numeric_left >= numeric_right
    if operator == "lt":
        return numeric_left < numeric_right
    if operator == "lte":
        return numeric_left <= numeric_right
    return False


def filter_operator_compatible(semantic_type: str, operator: str) -> bool:
    if operator in {"eq", "neq", "is_null", "is_not_null"}:
        return True
    if operator in TEXT_OPERATORS:
        return semantic_type in {"text", "category", "identifier", "currency_code"}
    if operator in NUMERIC_OPERATORS:
        return semantic_type in NUMERIC_SEMANTIC or semantic_type in {"date", "timestamp"}
    return False


def aggregation_compatible(aggregation: str, semantic_type: str | None) -> bool:
    if aggregation == "count":
        return True
    if aggregation == "count_distinct":
        return semantic_type is not None
    if aggregation in {"sum", "average", "min", "max"}:
        return semantic_type in NUMERIC_SEMANTIC
    return False


def validate_identity_records(values: list[Any]) -> tuple[bool, dict[str, int], str]:
    keys: list[str] = []
    nulls = 0
    for item in values:
        key = cell_key(item)
        if key is None:
            nulls += 1
        else:
            keys.append(key)
    unique = len(set(keys))
    counts = {"row_count": len(values), "null_count": nulls, "distinct_count": unique}
    if nulls:
        return False, counts, "Identity values include nulls and cannot be used as a business identifier."
    if unique != len(keys):
        return False, counts, "Identity values are not unique."
    if not keys:
        return False, counts, "Identity column has no values."
    return True, counts, "Identity values are unique and non-null on accessible records."


def relationship_integrity(
    source_values: list[Any],
    target_values: list[Any],
    cardinality: str,
) -> tuple[str, dict[str, int], str]:
    source_keys = [key for key in (cell_key(item) for item in source_values) if key is not None]
    target_keys = [cell_key(item) for item in target_values]
    target_present = [key for key in target_keys if key is not None]
    source_set = set(source_keys)
    unmatched = [key for key in target_present if key not in source_set]
    nulls = len(target_keys) - len(target_present)
    counts = {
        "source_count": len(source_keys),
        "target_count": len(target_keys),
        "null_references": nulls,
        "unmatched_references": len(unmatched),
        "distinct_source": len(source_set),
        "distinct_target": len(set(target_present)),
    }
    if unmatched:
        return (
            "fail",
            counts,
            f"{len(unmatched)} target reference(s) do not match a source identity. Source records were not modified.",
        )
    source_unique = len(source_set) == len(source_keys)
    target_unique = len(set(target_present)) == len(target_present)
    if cardinality == "one_to_one" and (not source_unique or not target_unique):
        return "fail", counts, "Declared one-to-one cardinality is violated by duplicate keys."
    if cardinality == "one_to_many" and not source_unique:
        return "fail", counts, "Declared one-to-many cardinality requires unique source keys."
    if cardinality == "many_to_one" and not target_unique:
        return "fail", counts, "Declared many-to-one cardinality requires unique target keys."
    message = "Relationship references match on accessible local records."
    if nulls:
        message += f" {nulls} optional null reference(s) were counted and not treated as matches."
    return "pass", counts, message
