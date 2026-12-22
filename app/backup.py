"""Offline backup and restore of application-owned state: python -m app.backup create|verify|restore FILE

Rows are stored as portable JSON lines, so a SQLite backup can be restored into PostgreSQL.
Checksums detect corruption, not tampering: keep archives in private storage.
"""
from __future__ import annotations

import argparse
from collections.abc import Iterator
from datetime import date, datetime, timezone
from hashlib import file_digest
import io
import json
import os
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
from typing import Any

from sqlalchemy import JSON, Connection, DateTime, MetaData, Table, func, insert, inspect, select
from sqlalchemy.engine import Engine

from app.config import Settings, load_settings
from app.datasets.storage import LocalDatasetStorage
from app.db.migrate import current_revision, upgrade
from app.db.session import init_engine
from app.persistence import check_persistence, initialization_lock

FORMAT = 1
BATCH = 500


class BackupError(RuntimeError):
    """The archive or the destination is not safe to use."""


def create(settings: Settings, target: Path) -> dict[str, Any]:
    if target.exists():
        raise BackupError(f"{target} already exists.")
    engine = init_engine(settings.database_url)
    revision = current_revision(engine)
    if revision is None:
        raise BackupError("The database has no application schema.")
    storage = LocalDatasetStorage(settings)
    manifest: dict[str, Any] = {
        "format": FORMAT,
        "schema_revision": revision,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_database": engine.dialect.name,
        "tables": {},
        "files": {},
        "missing_files": [],
        "sha256": {},
    }
    with TemporaryDirectory() as work:
        members: dict[str, Path] = {}
        with _snapshot(engine) as connection:
            for table in _tables(connection):
                path = Path(work) / f"{table.name}.jsonl"
                manifest["tables"][table.name] = _dump(connection, table, path)
                members[f"tables/{table.name}.jsonl"] = path
            for workspace_id, key, expected in _stored_files(connection):
                name = f"files/{workspace_id}/{key}"
                if not storage.exists(workspace_id, key):
                    manifest["missing_files"].append(name)
                    continue
                members[name] = storage.resolve(workspace_id, key)
                manifest["files"][name] = expected
        for name, path in members.items():
            manifest["sha256"][name] = digest = _sha256(path)
            if manifest["files"].get(name) not in {None, digest}:
                raise BackupError(f"{name} does not match its recorded content hash.")
        _write_archive(target, manifest, members)
    return _summary(manifest)


def _write_archive(target: Path, manifest: dict[str, Any], members: dict[str, Path]) -> None:
    # Exclusive create instead of link or rename: backup targets are often SMB shares.
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as raw:
            with tarfile.open(fileobj=raw, mode="w:gz") as archive:
                body = json.dumps(manifest, indent=2).encode()
                info = tarfile.TarInfo("manifest.json")
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
                for name, path in members.items():
                    archive.add(path, arcname=name, recursive=False)
            raw.flush()
            os.fsync(raw.fileno())
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def verify(source: Path) -> dict[str, Any]:
    with tarfile.open(source, "r:gz") as archive:
        return _summary(_verified_manifest(archive))


def restore(settings: Settings, source: Path) -> dict[str, Any]:
    """Restore into an empty destination only. Existing data is never replaced."""
    check_persistence(settings)
    storage = LocalDatasetStorage(settings)
    engine = init_engine(settings.database_url)
    with tarfile.open(source, "r:gz") as archive, initialization_lock(engine):
        manifest = _verified_manifest(archive)
        revision = manifest["schema_revision"]
        with engine.connect() as connection:
            if any(connection.scalar(select(func.count()).select_from(table)) for table in _tables(connection)):
                raise BackupError("The destination database already contains data. Restore into an empty database.")
        if current_revision(engine) not in {None, revision}:
            raise BackupError("The destination schema differs from the backup. Restore into an empty database.")
        for name in manifest["files"]:
            path = _file_path(storage, name)
            if path.exists() and _sha256(path) != manifest["sha256"][name]:
                raise BackupError(f"A different file already exists for {name}.")
        upgrade(settings.database_url, revision)
        for name in manifest["files"]:
            _write_file(archive, name, _file_path(storage, name))
        with engine.begin() as connection:
            tables = {table.name: table for table in _tables(connection)}
            if set(tables) != set(manifest["tables"]):
                raise BackupError("The backup tables do not match its schema revision.")
            for name, table in tables.items():
                _load(connection, table, _open(archive, f"tables/{name}.jsonl"))
                if connection.scalar(select(func.count()).select_from(table)) != manifest["tables"][name]:
                    raise BackupError(f"Row count mismatch after restoring {name}.")
        upgrade(settings.database_url)
    return _summary(manifest)


def _snapshot(engine: Engine) -> Connection:
    if engine.dialect.name == "postgresql":
        return engine.connect().execution_options(isolation_level="REPEATABLE READ")
    connection = engine.connect()
    # sqlite3 opens no transaction for SELECT, so tables could otherwise be read at different moments.
    connection.exec_driver_sql("BEGIN")
    return connection


def _tables(connection: Connection) -> list[Table]:
    """Parents first."""
    metadata = MetaData()
    metadata.reflect(connection)
    return [table for table in metadata.sorted_tables if table.name != "alembic_version"]


def _stored_files(connection: Connection) -> list[Any]:
    if not inspect(connection).has_table("dataset_versions"):
        return []
    versions = Table("dataset_versions", MetaData(), autoload_with=connection, resolve_fks=False)
    return list(
        connection.execute(
            select(versions.c.workspace_id, versions.c.storage_key, versions.c.content_hash).where(
                versions.c.storage_kind == "local_file", versions.c.storage_key.is_not(None)
            )
        )
    )


def _dump(connection: Connection, table: Table, path: Path) -> int:
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for row in connection.execute(select(table)).mappings():
            values = dict(row)
            if table.name == "operator_bindings":
                values["config_json"] = {}  # cloud identifiers, rebuilt from the environment at startup
            handle.write(json.dumps(values, default=_encode) + "\n")
            count += 1
    return count


def _encode(value: Any) -> str:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    raise TypeError(f"Unsupported column value: {type(value).__name__}")


def _load(connection: Connection, table: Table, lines: Any) -> None:
    dates = [column.name for column in table.columns if isinstance(column.type, DateTime)]
    for column in table.columns:
        if isinstance(column.type, JSON) and column.nullable:
            column.type.none_as_null = True
    batch: list[dict[str, Any]] = []
    for line in lines:
        row = json.loads(line)
        for name in dates:
            if row[name] is not None:
                value = datetime.fromisoformat(row[name])
                row[name] = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        batch.append(row)
        if len(batch) == BATCH:
            connection.execute(insert(table), batch)
            batch = []
    if batch:
        connection.execute(insert(table), batch)


def _verified_manifest(archive: tarfile.TarFile) -> dict[str, Any]:
    """Nothing is written before every member has been checked."""
    try:
        manifest = json.load(_open(archive, "manifest.json"))
        if manifest["format"] != FORMAT:
            raise BackupError("Unsupported backup format.")
        expected = {"manifest.json", *manifest["sha256"]}
        if sorted(archive.getnames()) != sorted(expected):
            raise BackupError("The archive contents do not match its manifest.")
        for name, digest in manifest["sha256"].items():
            if file_digest(_open(archive, name), "sha256").hexdigest() != digest:
                raise BackupError(f"Checksum mismatch: {name}")
    except (tarfile.TarError, EOFError, OSError, KeyError, ValueError) as exc:
        raise BackupError("The archive is damaged or is not a Cortex Aion backup.") from exc
    return manifest


def _open(archive: tarfile.TarFile, name: str) -> Any:
    member = archive.extractfile(name)  # KeyError when absent, None unless a regular file
    if member is None or not archive.getmember(name).isreg():
        raise BackupError(f"Unexpected archive member: {name}")
    return member


def _file_path(storage: LocalDatasetStorage, name: str) -> Path:
    _prefix, workspace_id, key = name.split("/")
    return storage.resolve(workspace_id, key)


def _write_file(archive: tarfile.TarFile, name: str, target: Path) -> None:
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f".{target.name}.partial")
    with partial.open("wb") as handle:
        for chunk in _chunks(_open(archive, name)):
            handle.write(chunk)
        handle.flush()
        os.fsync(handle.fileno())
    partial.replace(target)


def _chunks(stream: Any) -> Iterator[bytes]:
    while chunk := stream.read(1024 * 1024):
        yield chunk


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def _summary(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_revision": manifest["schema_revision"],
        "created_at": manifest["created_at"],
        "tables": len(manifest["tables"]),
        "rows": sum(manifest["tables"].values()),
        "files": len(manifest["files"]),
        "missing_files": len(manifest["missing_files"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.backup", description=__doc__)
    parser.add_argument("command", choices=["create", "verify", "restore"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            result = verify(args.file)
        else:
            result = {"create": create, "restore": restore}[args.command](load_settings(), args.file)
    except BackupError as exc:
        print(f"{args.command} failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"command": args.command, "ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
