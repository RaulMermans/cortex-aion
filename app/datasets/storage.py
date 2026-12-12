"""Bounded local file storage. Paths are application-generated; never user-supplied."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from app.config import Settings
from app.datasets.errors import StorageError, UploadLimitError
from app.datasets.models import IDENTIFIER_RE


class LocalDatasetStorage:
    def __init__(self, settings: Settings) -> None:
        self.root = settings.data_storage_path.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.max_upload_bytes = settings.max_upload_bytes
        self.max_storage_bytes = settings.max_storage_bytes

    def _workspace_dir(self, workspace_id: str) -> Path:
        if not self._safe_id(workspace_id):
            raise StorageError("Invalid workspace storage identifier.")
        path = (self.root / workspace_id).resolve()
        self._assert_inside(path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _assert_inside(self, path: Path) -> None:
        try:
            path.resolve().relative_to(self.root)
        except ValueError as exc:
            raise StorageError("Storage path escaped the configured root.") from exc
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if self.root in parent.parents or parent == self.root):
            raise StorageError("Symlink storage paths are not allowed.")

    @staticmethod
    def _safe_id(value: str) -> bool:
        import re

        return bool(re.fullmatch(IDENTIFIER_RE, value))

    def used_bytes(self) -> int:
        total = 0
        for item in self.root.rglob("*"):
            if item.is_file() and not item.is_symlink():
                total += item.stat().st_size
        return total

    def write_bytes(self, workspace_id: str, payload: bytes, *, filename_hint: str | None = None) -> tuple[str, str, int]:
        if len(payload) > self.max_upload_bytes:
            raise UploadLimitError(f"Upload exceeds the {self.max_upload_bytes} byte limit.")
        if self.used_bytes() + len(payload) > self.max_storage_bytes:
            raise UploadLimitError("Local dataset storage quota would be exceeded.")
        digest = sha256(payload).hexdigest()
        object_id = str(uuid4())
        directory = self._workspace_dir(workspace_id)
        target = directory / object_id
        tmp = directory / f".{object_id}.partial"
        try:
            tmp.write_bytes(payload)
            tmp.replace(target)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            raise StorageError("Failed to persist uploaded bytes.") from exc
        _ = filename_hint
        return object_id, digest, len(payload)

    def write_stream(self, workspace_id: str, stream: BinaryIO) -> tuple[str, str, int]:
        hasher = sha256()
        size = 0
        object_id = str(uuid4())
        directory = self._workspace_dir(workspace_id)
        tmp = directory / f".{object_id}.partial"
        target = directory / object_id
        try:
            with tmp.open("wb") as handle:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > self.max_upload_bytes:
                        raise UploadLimitError(f"Upload exceeds the {self.max_upload_bytes} byte limit.")
                    hasher.update(chunk)
                    handle.write(chunk)
            if size == 0:
                raise UploadLimitError("Empty uploads are not accepted.")
            if self.used_bytes() + size > self.max_storage_bytes:
                raise UploadLimitError("Local dataset storage quota would be exceeded.")
            tmp.replace(target)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        return object_id, hasher.hexdigest(), size

    def resolve(self, workspace_id: str, storage_key: str) -> Path:
        if not self._safe_id(workspace_id) or not self._safe_id(storage_key):
            raise StorageError("Invalid storage reference.")
        path = (self.root / workspace_id / storage_key).resolve()
        self._assert_inside(path)
        if path.is_symlink():
            raise StorageError("Symlink storage paths are not allowed.")
        return path

    def exists(self, workspace_id: str, storage_key: str) -> bool:
        try:
            path = self.resolve(workspace_id, storage_key)
        except StorageError:
            return False
        return path.is_file()

    def read_bytes(self, workspace_id: str, storage_key: str) -> bytes:
        path = self.resolve(workspace_id, storage_key)
        if not path.is_file():
            raise StorageError("Stored dataset file is missing.")
        return path.read_bytes()

    def delete(self, workspace_id: str, storage_key: str) -> None:
        try:
            path = self.resolve(workspace_id, storage_key)
        except StorageError:
            return
        path.unlink(missing_ok=True)

    def opaque_reference(self, storage_key: str) -> str:
        return f"local://{storage_key}"
