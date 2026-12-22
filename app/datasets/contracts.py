"""Structural data contracts. Evaluative only — original data is never rewritten."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from app.datasets.errors import InvalidContractError, ProviderUnavailableError
from app.datasets.inspection import _parse_decimal
from app.datasets.models import ContractRuleKind, InferredType

ALLOWED_TYPES: set[str] = {
    "string",
    "integer",
    "decimal",
    "boolean",
    "date",
    "timestamp",
    "null",
    "unknown",
}


def normalize_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rules:
        raise InvalidContractError("A contract must include at least one rule.")
    if len(rules) > 50:
        raise InvalidContractError("A contract may include at most 50 rules.")
    normalized: list[dict[str, Any]] = []
    for index, raw in enumerate(rules):
        kind = raw.get("kind")
        if kind not in {
            "required_column",
            "expected_type",
            "non_null",
            "unique",
            "numeric_range",
            "allowed_values",
        }:
            raise InvalidContractError(f"Unsupported contract rule: {kind}.")
        column = str(raw.get("column") or "").strip()
        if not column:
            raise InvalidContractError("Each rule requires a column name.")
        rule: dict[str, Any] = {
            "id": str(raw.get("id") or f"rule-{index + 1}"),
            "kind": kind,
            "column": column,
            "description": _description(kind, column, raw),
        }
        if kind == "expected_type":
            expected = raw.get("expected_type")
            if expected not in ALLOWED_TYPES:
                raise InvalidContractError("expected_type is not a supported application type.")
            rule["expected_type"] = expected
        if kind == "numeric_range":
            if raw.get("minimum") is None and raw.get("maximum") is None:
                raise InvalidContractError("numeric_range requires minimum and/or maximum.")
            rule["minimum"] = raw.get("minimum")
            rule["maximum"] = raw.get("maximum")
        if kind == "allowed_values":
            values = raw.get("values") or raw.get("allowed_values")
            if not isinstance(values, list) or not values:
                raise InvalidContractError("allowed_values requires a non-empty values list.")
            if len(values) > 100:
                raise InvalidContractError("allowed_values is limited to 100 entries.")
            rule["values"] = [str(item) for item in values]
        normalized.append(rule)
    return normalized


def evaluate_contract(
    *,
    rules: list[dict[str, Any]],
    columns: list[dict[str, Any]],
    records: Optional[list[dict[str, Any]]],
    version_id: str,
    available: bool,
    unavailable_reason: str | None = None,
    schema_only: bool = False,
) -> dict[str, Any]:
    evaluated_at = datetime.now(timezone.utc)
    results = []
    for rule in rules:
        if schema_only and rule["kind"] in {"required_column", "expected_type"}:
            results.append(_evaluate_rule(rule, columns, []))
            continue
        if not available or records is None:
            results.append(
                {
                    "rule_id": rule["id"],
                    "kind": rule["kind"],
                    "column": rule["column"],
                    "description": rule["description"],
                    "status": "not_evaluated",
                    "evaluated_records": None,
                    "violation_count": None,
                    "notes": unavailable_reason or "Dataset version is not available for evaluation.",
                }
            )
            continue
        results.append(_evaluate_rule(rule, columns, records))
    return {
        "id": str(uuid4()),
        "version_id": version_id,
        "evaluated_at": evaluated_at.isoformat(),
        "evaluation_scope": "full" if available else "schema" if schema_only else "none",
        "results": results,
    }


def _evaluate_rule(rule: dict[str, Any], columns: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, Any]:
    names = {item["name"]: item for item in columns}
    column = rule["column"]
    present = column in names
    row_count = len(records)
    if rule["kind"] == "required_column":
        return _result(rule, "pass" if present else "fail", row_count if present else 0, 0 if present else 1)
    if not present:
        return _result(rule, "fail", 0, 1, "Column is not present on this version.")
    values = [row.get(column) for row in records]
    if rule["kind"] == "expected_type":
        actual = names[column]["inferred_type"]
        expected = rule["expected_type"]
        ok = actual == expected
        return _result(
            rule,
            "pass" if ok else "fail",
            row_count,
            0 if ok else 1,
            f"Inferred type is {actual}; expected {expected}.",
        )
    if rule["kind"] == "non_null":
        violations = sum(1 for item in values if _missing(item))
        return _result(rule, "pass" if violations == 0 else "fail", row_count, violations)
    if rule["kind"] == "unique":
        seen: dict[str, int] = {}
        for item in values:
            if _missing(item):
                continue
            key = str(item)
            seen[key] = seen.get(key, 0) + 1
        duplicates = sum(count - 1 for count in seen.values() if count > 1)
        return _result(rule, "pass" if duplicates == 0 else "fail", row_count, duplicates)
    if rule["kind"] == "numeric_range":
        minimum = rule.get("minimum")
        maximum = rule.get("maximum")
        violations = 0
        evaluated = 0
        for item in values:
            if _missing(item):
                continue
            number = _parse_decimal(item)
            if number is None:
                violations += 1
                evaluated += 1
                continue
            evaluated += 1
            if minimum is not None and number < float(minimum):
                violations += 1
            elif maximum is not None and number > float(maximum):
                violations += 1
        return _result(rule, "pass" if violations == 0 else "fail", evaluated, violations)
    if rule["kind"] == "allowed_values":
        allowed = {str(item) for item in rule["values"]}
        violations = 0
        evaluated = 0
        for item in values:
            if _missing(item):
                continue
            evaluated += 1
            if str(item) not in allowed:
                violations += 1
        return _result(rule, "pass" if violations == 0 else "fail", evaluated, violations)
    raise InvalidContractError(f"Unsupported rule kind: {rule['kind']}.")


def _result(
    rule: dict[str, Any],
    status: str,
    evaluated: Optional[int],
    violations: Optional[int],
    notes: str | None = None,
) -> dict[str, Any]:
    return {
        "rule_id": rule["id"],
        "kind": rule["kind"],
        "column": rule["column"],
        "description": rule["description"],
        "status": status,
        "evaluated_records": evaluated,
        "violation_count": violations,
        "notes": notes,
    }


def _missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _description(kind: ContractRuleKind, column: str, raw: dict[str, Any]) -> str:
    if kind == "required_column":
        return f"Column '{column}' must be present."
    if kind == "expected_type":
        return f"Column '{column}' should have type {raw.get('expected_type')}."
    if kind == "non_null":
        return f"Column '{column}' must not contain missing values."
    if kind == "unique":
        return f"Column '{column}' values must be unique among non-null records."
    if kind == "numeric_range":
        return f"Column '{column}' numeric values must stay within the declared range."
    return f"Column '{column}' values must be in the allowed set."
