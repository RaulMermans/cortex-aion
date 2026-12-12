"""Schema inspection for bounded tabular files. Structure only — not business meaning."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from typing import Any, Optional

from app.config import Settings
from app.datasets.errors import InvalidDatasetError, MalformedDatasetError, UnsupportedFormatError, UploadLimitError
from app.datasets.models import InferredType

BOOLEAN_TRUE = {"true", "t", "yes", "y", "1"}
BOOLEAN_FALSE = {"false", "f", "no", "n", "0"}
LEADING_ZERO = __import__("re").compile(r"^0[0-9]+$")


class ColumnInspection:
    def __init__(
        self,
        name: str,
        ordinal: int,
        original_type: Optional[str],
        inferred_type: InferredType,
        inference_origin: str,
        nullable: Optional[bool],
        potential_identifier: bool,
        inference_confidence: Optional[float],
        inference_notes: Optional[str],
        description: Optional[str] = None,
    ) -> None:
        self.name = name
        self.ordinal = ordinal
        self.original_type = original_type
        self.inferred_type = inferred_type
        self.inference_origin = inference_origin
        self.nullable = nullable
        self.potential_identifier = potential_identifier
        self.inference_confidence = inference_confidence
        self.inference_notes = inference_notes
        self.description = description


class TableInspection:
    def __init__(
        self,
        rows: list[dict[str, Any]],
        columns: list[ColumnInspection],
        warnings: list[str],
        format: str,
        encoding: Optional[str] = None,
        delimiter: Optional[str] = None,
    ) -> None:
        self.rows = rows
        self.columns = columns
        self.warnings = warnings
        self.format = format
        self.encoding = encoding
        self.delimiter = delimiter

    @property
    def row_count(self) -> int:
        return len(self.rows)

    @property
    def column_count(self) -> int:
        return len(self.columns)


def inspect_records(
    records: list[dict[str, Any]],
    *,
    settings: Settings,
    original_types: dict[str, str] | None = None,
    origin: str = "inferred",
) -> TableInspection:
    if not records:
        raise MalformedDatasetError("Empty datasets are not accepted.")
    if len(records) > settings.max_tabular_rows:
        raise UploadLimitError(f"Row count exceeds the {settings.max_tabular_rows} limit.")
    names = list(records[0].keys())
    if len(names) > settings.max_columns:
        raise UploadLimitError(f"Column count exceeds the {settings.max_columns} limit.")
    if len(set(names)) != len(names):
        raise MalformedDatasetError("Duplicate column names are not allowed.")
    if any(not str(name).strip() for name in names):
        raise MalformedDatasetError("Column names must be non-empty.")
    warnings: list[str] = []
    columns: list[ColumnInspection] = []
    originals = original_types or {}
    for index, name in enumerate(names):
        values = [row.get(name) for row in records]
        inspection = inspect_column(
            name=str(name),
            ordinal=index,
            values=values,
            original_type=originals.get(str(name)),
            origin=origin if str(name) in originals else "inferred",
            cell_limit=settings.max_cell_length,
        )
        columns.append(inspection)
        if inspection.inference_notes:
            warnings.append(f"{name}: {inspection.inference_notes}")
    return TableInspection(rows=records, columns=columns, warnings=warnings, format="records")


def inspect_column(
    *,
    name: str,
    ordinal: int,
    values: list[Any],
    original_type: Optional[str],
    origin: str,
    cell_limit: int,
) -> ColumnInspection:
    notes: list[str] = []
    normalized: list[Any] = []
    for value in values:
        if isinstance(value, str) and len(value) > cell_limit:
            raise MalformedDatasetError(f"Cell in column '{name}' exceeds the {cell_limit} character limit.")
        normalized.append(_normalize_missing(value))
    non_null = [item for item in normalized if item is not None]
    nullable = len(non_null) < len(normalized)
    inferred, confidence, extra = infer_type(non_null)
    notes.extend(extra)
    identifier = is_potential_identifier(non_null, inferred, len(normalized), len(non_null))
    if identifier:
        notes.append("High uniqueness; flagged as a potential identifier, not a primary key.")
    return ColumnInspection(
        name=name,
        ordinal=ordinal,
        original_type=original_type,
        inferred_type=inferred,
        inference_origin=origin if original_type else "inferred",
        nullable=nullable,
        potential_identifier=identifier,
        inference_confidence=confidence,
        inference_notes="; ".join(notes) if notes else None,
    )


def _normalize_missing(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and value != value:  # NaN
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def infer_type(values: list[Any]) -> tuple[InferredType, float, list[str]]:
    if not values:
        return "null", 1.0, ["Column is entirely missing; type is unknown."]
    notes: list[str] = []
    if any(isinstance(item, (dict, list, tuple, set)) for item in values):
        raise MalformedDatasetError("Nested or complex cell values are not supported.")
    as_strings = [item if isinstance(item, str) else str(item) for item in values]
    if any(LEADING_ZERO.match(item.strip()) for item in as_strings if item.strip()):
        notes.append("Leading-zero values preserved as string identifiers.")
        return "string", 0.9, notes
    bools = [_parse_bool(item) for item in values]
    bool_tokens = {str(item).strip().lower() for item in values}
    named_bool = bool_tokens & ({"true", "t", "yes", "y", "false", "f", "no", "n"})
    if all(item is not None for item in bools) and (named_bool or all(isinstance(item, bool) for item in values)):
        return "boolean", 1.0 if all(isinstance(item, bool) for item in values) else 0.8, notes
    ints = [_parse_int(item) for item in values]
    if all(item is not None for item in ints):
        return "integer", 1.0 if all(isinstance(item, int) and not isinstance(item, bool) for item in values) else 0.85, notes
    decimals = [_parse_decimal(item) for item in values]
    if all(item is not None for item in decimals):
        notes.append("Numeric values treated as decimal; monetary semantics are not inferred.")
        return "decimal", 0.85, notes
    timestamps = [_parse_timestamp(item) for item in values]
    if all(item is not None for item in timestamps):
        notes.append("Timestamps parsed without inventing a timezone.")
        return "timestamp", 0.8, notes
    dates = [_parse_date(item) for item in values]
    if all(item is not None for item in dates):
        notes.append("Date values parsed as calendar dates, not timestamps.")
        return "date", 0.8, notes
    kinds = {_kind(item) for item in values}
    if len(kinds) > 1:
        notes.append("Mixed types remain strings; values were not coerced.")
        return "string", 0.4, notes
    return "string", 0.7, notes


def is_potential_identifier(non_null: list[Any], inferred: InferredType, row_count: int, non_null_count: int) -> bool:
    if inferred not in {"string", "integer"}:
        return False
    if non_null_count == 0 or non_null_count != row_count:
        return False
    distinct = len({_canonical(item) for item in non_null})
    return distinct == non_null_count and non_null_count >= 2


def _canonical(value: Any) -> str:
    return str(value).strip()


def _kind(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "decimal"
    if isinstance(value, datetime):
        return "timestamp"
    if isinstance(value, date):
        return "date"
    return "string"


def _parse_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in {0, 1} and not isinstance(value, bool):
        return None
    text = str(value).strip().lower()
    if text in BOOLEAN_TRUE:
        return True
    if text in BOOLEAN_FALSE:
        return False
    return None


def _parse_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    text = str(value).strip().replace("_", "")
    if LEADING_ZERO.match(text):
        return None
    if text.startswith("+"):
        text = text[1:]
    if text.startswith("-") and text[1:].isdigit():
        return int(text)
    if text.isdigit():
        return int(text)
    return None


def _parse_decimal(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(" ", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _parse_date(value: Any) -> Optional[date]:
    if isinstance(value, datetime):
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if "T" in str(value) or " " in str(value).strip():
        return parsed
    return None


def parquet_type_name(arrow_type: Any) -> str:
    return str(arrow_type)


def map_arrow_type(arrow_type: Any) -> tuple[InferredType, str]:
    import pyarrow as pa

    if pa.types.is_integer(arrow_type):
        return "integer", "source_native"
    if pa.types.is_floating(arrow_type) or pa.types.is_decimal(arrow_type):
        return "decimal", "source_native"
    if pa.types.is_boolean(arrow_type):
        return "boolean", "source_native"
    if pa.types.is_timestamp(arrow_type) or pa.types.is_time(arrow_type):
        return "timestamp", "source_native"
    if pa.types.is_date(arrow_type):
        return "date", "source_native"
    if pa.types.is_null(arrow_type):
        return "null", "source_native"
    if pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type) or pa.types.is_binary(arrow_type):
        return "string", "source_native"
    if pa.types.is_struct(arrow_type) or pa.types.is_list(arrow_type) or pa.types.is_map(arrow_type):
        raise UnsupportedFormatError("Nested Parquet types are not supported.")
    return "unknown", "source_native"


def json_depth(value: Any, depth: int = 1) -> int:
    if isinstance(value, dict):
        if not value:
            return depth
        return max(json_depth(item, depth + 1) for item in value.values())
    if isinstance(value, list):
        if not value:
            return depth
        return max(json_depth(item, depth + 1) for item in value)
    return depth


def detect_format(filename: str | None, content_type: str | None, payload: bytes) -> str:
    name = (filename or "").lower()
    ctype = (content_type or "").lower()
    if name.endswith(".csv") or "csv" in ctype:
        candidate = "csv"
    elif name.endswith(".json") or "json" in ctype:
        candidate = "json"
    elif name.endswith(".parquet") or name.endswith(".pq") or "parquet" in ctype:
        candidate = "parquet"
    else:
        candidate = _sniff_bytes(payload)
    if candidate == "parquet" and payload[:4] == b"PAR1":
        return "parquet"
    if candidate == "json":
        stripped = payload.lstrip()
        if stripped.startswith(b"[") or stripped.startswith(b"{"):
            return "json"
        raise UnsupportedFormatError("JSON payload must be a JSON array of objects.")
    if candidate == "csv":
        return "csv"
    sniffed = _sniff_bytes(payload)
    if sniffed:
        return sniffed
    raise UnsupportedFormatError("Unsupported or unrecognized file format. CSV, JSON and Parquet are accepted.")


def _sniff_bytes(payload: bytes) -> str | None:
    if payload[:4] == b"PAR1":
        return "parquet"
    stripped = payload.lstrip()
    if stripped.startswith(b"[") or stripped.startswith(b"{"):
        return "json"
    if b"," in payload[:2048] or b";" in payload[:2048] or b"\t" in payload[:2048]:
        return "csv"
    return None


def type_supports_operator(column_type: str, operator: str) -> bool:
    if operator in {"is_null", "is_not_null"}:
        return True
    if operator == "contains":
        return column_type in {"string", "unknown"}
    if operator in {"gt", "gte", "lt", "lte"}:
        return column_type in {"integer", "decimal", "date", "timestamp"}
    if operator in {"eq", "neq"}:
        return True
    return False


def value_histogram(values: list[Any], *, limit: int = 5) -> list[dict[str, Any]]:
    counts = Counter(_canonical(item) for item in values if item is not None)
    return [{"value": key, "count": count} for key, count in counts.most_common(limit)]
