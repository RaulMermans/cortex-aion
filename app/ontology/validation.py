from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from app.compare import apply_typed_filter, cell_key as cell_key
from app.db.models import utcnow
from app.ontology.models import IDENTIFIER_COMPATIBLE, NUMERIC_SEMANTIC, SEMANTIC_TO_PHYSICAL
from app.ontology.schemas import ValidationFinding

NUMERIC_OPERATORS = {"gt", "gte", "lt", "lte"}
TEXT_OPERATORS = {"contains"}

# Cardinality direction:
# - one_to_many: source is the identity (one) side; target holds foreign keys (many).
# - many_to_one: source holds foreign keys (many); target is the identity (one) side.
# - one_to_one: source is treated as the identity side and target as the referencing side
#   (same unmatched direction as one_to_many). Both sides must be unique.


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


def apply_filter(
    value: Any,
    operator: str,
    expected: Any,
    *,
    semantic_type: str | None = None,
    inferred_type: str | None = None,
) -> bool:
    return apply_typed_filter(
        value,
        operator,
        expected,
        semantic_type=semantic_type,
        inferred_type=inferred_type,
    )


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
    source_keys = [cell_key(item) for item in source_values]
    target_keys = [cell_key(item) for item in target_values]
    source_present = [key for key in source_keys if key is not None]
    target_present = [key for key in target_keys if key is not None]
    source_set = set(source_present)
    target_set = set(target_present)
    if cardinality == "many_to_one":
        identity_set = target_set
        references = source_present
        nulls = len(source_keys) - len(source_present)
        unmatched = [key for key in references if key not in identity_set]
        unique_ok = len(target_set) == len(target_present)
        uniqueness_message = "Declared many-to-one cardinality requires unique target keys."
        unmatched_side = "source"
    else:
        identity_set = source_set
        references = target_present
        nulls = len(target_keys) - len(target_present)
        unmatched = [key for key in references if key not in identity_set]
        unmatched_side = "target"
        if cardinality == "one_to_one":
            unique_ok = len(source_set) == len(source_present) and len(target_set) == len(target_present)
            uniqueness_message = "Declared one-to-one cardinality is violated by duplicate keys."
        else:
            unique_ok = len(source_set) == len(source_present)
            uniqueness_message = "Declared one-to-many cardinality requires unique source keys."
    counts = {
        "source_count": len(source_keys),
        "target_count": len(target_keys),
        "null_references": nulls,
        "unmatched_references": len(unmatched),
        "distinct_source": len(source_set),
        "distinct_target": len(target_set),
    }
    if unmatched:
        return (
            "fail",
            counts,
            f"{len(unmatched)} {unmatched_side} reference(s) do not match the identity side. Source records were not modified.",
        )
    if not unique_ok:
        return "fail", counts, uniqueness_message
    message = "Relationship references match on accessible local records."
    if nulls:
        message += f" {nulls} optional null reference(s) were counted and not treated as matches."
    return "pass", counts, message
