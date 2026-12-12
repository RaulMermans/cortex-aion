"""Validate and parse CSV, tabular JSON and Parquet without silent coercion."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from app.config import Settings
from app.datasets.errors import MalformedDatasetError, UnsupportedFormatError, UploadLimitError
from app.datasets.inspection import (
    ColumnInspection,
    TableInspection,
    detect_format,
    inspect_column,
    inspect_records,
    json_depth,
    map_arrow_type,
    parquet_type_name,
)
from app.datasets.models import CSV_DELIMITERS, CSV_ENCODINGS


def ingest_payload(
    payload: bytes,
    *,
    settings: Settings,
    filename: str | None = None,
    content_type: str | None = None,
) -> TableInspection:
    if len(payload) > settings.max_upload_bytes:
        raise UploadLimitError(f"Upload exceeds the {settings.max_upload_bytes} byte limit.")
    if not payload:
        raise MalformedDatasetError("Empty uploads are not accepted.")
    fmt = detect_format(filename, content_type, payload)
    if fmt == "csv":
        table = ingest_csv(payload, settings)
    elif fmt == "json":
        table = ingest_json(payload, settings)
    elif fmt == "parquet":
        table = ingest_parquet(payload, settings)
    else:
        raise UnsupportedFormatError("Unsupported format.")
    table.format = fmt
    return table


def ingest_csv(payload: bytes, settings: Settings) -> TableInspection:
    text = None
    encoding_used = None
    last_error: Exception | None = None
    for encoding in CSV_ENCODINGS:
        try:
            text = payload.decode(encoding)
            encoding_used = encoding
            break
        except UnicodeDecodeError as exc:
            last_error = exc
    if text is None:
        raise MalformedDatasetError("CSV must be UTF-8 encoded.") from last_error
    sample = text[:8192]
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="".join(CSV_DELIMITERS))
        delimiter = dialect.delimiter
    except csv.Error:
        if ";" in sample.splitlines()[0] if sample.splitlines() else False:
            delimiter = ";"
        elif "\t" in sample.splitlines()[0] if sample.splitlines() else False:
            delimiter = "\t"
    if delimiter not in CSV_DELIMITERS:
        raise MalformedDatasetError("CSV delimiter must be comma, semicolon or tab.")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if reader.fieldnames is None:
        raise MalformedDatasetError("CSV header row is required.")
    names = [name if name is not None else "" for name in reader.fieldnames]
    if any(not item.strip() for item in names):
        raise MalformedDatasetError("CSV header contains an empty column name.")
    if len(set(names)) != len(names):
        raise MalformedDatasetError("Duplicate column names are not allowed.")
    if len(names) > settings.max_columns:
        raise UploadLimitError(f"Column count exceeds the {settings.max_columns} limit.")
    records: list[dict[str, Any]] = []
    for row in reader:
        if None in row:
            raise MalformedDatasetError("A CSV row has more fields than the header.")
        if any(key not in row or row[key] is None for key in names):
            raise MalformedDatasetError("A CSV row has fewer fields than the header. Malformed records are not discarded.")
        records.append({key: row[key] for key in names})
        if len(records) > settings.max_tabular_rows:
            raise UploadLimitError(f"Row count exceeds the {settings.max_tabular_rows} limit.")
    table = inspect_records(records, settings=settings)
    table.format = "csv"
    table.encoding = encoding_used
    table.delimiter = delimiter
    return table


def ingest_json(payload: bytes, settings: Settings) -> TableInspection:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MalformedDatasetError("JSON must be UTF-8 encoded.") from exc
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MalformedDatasetError(f"JSON is malformed: {exc.msg}.") from exc
    depth = json_depth(parsed)
    if depth > settings.max_json_depth:
        raise MalformedDatasetError(f"JSON nesting exceeds the depth limit of {settings.max_json_depth}.")
    if isinstance(parsed, dict):
        if "records" in parsed and isinstance(parsed["records"], list):
            parsed = parsed["records"]
        else:
            raise UnsupportedFormatError("JSON objects must be an array of flat records, or {\"records\": [...]}.")
    if not isinstance(parsed, list):
        raise UnsupportedFormatError("JSON must be an array of flat records.")
    if not parsed:
        raise MalformedDatasetError("Empty datasets are not accepted.")
    records: list[dict[str, Any]] = []
    keys: list[str] | None = None
    for index, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise UnsupportedFormatError("JSON records must be objects.")
        if any(isinstance(value, (dict, list)) for value in item.values()):
            raise UnsupportedFormatError("Nested JSON structures are not silently flattened.")
        row_keys = list(item.keys())
        if keys is None:
            keys = row_keys
        elif set(row_keys) != set(keys):
            raise MalformedDatasetError(f"JSON record {index} has a different set of keys.")
        records.append(item)
        if len(records) > settings.max_tabular_rows:
            raise UploadLimitError(f"Row count exceeds the {settings.max_tabular_rows} limit.")
    table = inspect_records(records, settings=settings)
    table.format = "json"
    table.encoding = "utf-8"
    return table


def ingest_parquet(payload: bytes, settings: Settings) -> TableInspection:
    """Inspect Parquet metadata before materializing records. Metadata is not a security boundary."""
    try:
        reader = pq.ParquetFile(pa.BufferReader(payload))
    except Exception as exc:
        raise MalformedDatasetError("Parquet file could not be parsed.") from exc
    schema = reader.schema_arrow
    names = list(schema.names)
    if len(names) > settings.max_columns:
        raise UploadLimitError(f"Column count exceeds the {settings.max_columns} limit.")
    if len(set(names)) != len(names):
        raise MalformedDatasetError("Duplicate column names are not allowed.")
    metadata = reader.metadata
    declared_rows = metadata.num_rows if metadata is not None else None
    if declared_rows == 0:
        raise MalformedDatasetError("Empty datasets are not accepted.")
    if declared_rows is not None and declared_rows > settings.max_tabular_rows:
        raise UploadLimitError(f"Row count exceeds the {settings.max_tabular_rows} limit.")
    records = _parquet_records(reader, settings)
    if not records:
        raise MalformedDatasetError("Empty datasets are not accepted.")
    original_types = {name: parquet_type_name(schema.field(name).type) for name in names}
    columns: list[ColumnInspection] = []
    warnings: list[str] = []
    for index, name in enumerate(names):
        inferred, origin = map_arrow_type(schema.field(name).type)
        values = [row.get(name) for row in records]
        inspection = inspect_column(
            name=name,
            ordinal=index,
            values=values,
            original_type=original_types[name],
            origin=origin,
            cell_limit=settings.max_cell_length,
        )
        inspection.inferred_type = inferred if inferred != "unknown" else inspection.inferred_type
        inspection.inference_origin = origin
        columns.append(inspection)
        if inspection.inference_notes:
            warnings.append(f"{name}: {inspection.inference_notes}")
    return TableInspection(rows=records, columns=columns, warnings=warnings, format="parquet")


def _parquet_records(reader: pq.ParquetFile, settings: Settings) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        for batch in reader.iter_batches(batch_size=1024):
            for row in batch.to_pylist():
                records.append(row)
                if len(records) > settings.max_tabular_rows:
                    raise UploadLimitError(f"Row count exceeds the {settings.max_tabular_rows} limit.")
    except UploadLimitError:
        raise
    except Exception as exc:
        raise MalformedDatasetError("Parquet file could not be parsed.") from exc
    return records
