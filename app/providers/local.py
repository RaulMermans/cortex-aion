"""Local Data Hub provider contracts. No silent fallback to synthetic records."""
from __future__ import annotations

from typing import Any, Protocol


class DatasetAccessProvider(Protocol):
    id: str

    def availability(self) -> str:
        ...

    def can_preview(self) -> bool:
        ...

    def can_profile(self) -> bool:
        ...


class LocalFileProvider:
    id = "local_file"

    def availability(self) -> str:
        return "available"

    def can_preview(self) -> bool:
        return True

    def can_profile(self) -> bool:
        return True


class SyntheticFixtureProvider:
    id = "synthetic_fixture"

    def availability(self) -> str:
        return "available"

    def can_preview(self) -> bool:
        return True

    def can_profile(self) -> bool:
        return True


class ExternalReferenceProvider:
    id = "external_reference"

    def availability(self) -> str:
        return "registered_not_connected"

    def can_preview(self) -> bool:
        return False

    def can_profile(self) -> bool:
        return False

    def preview(self) -> dict[str, Any]:
        raise RuntimeError("External preview is not implemented.")

    def profile(self) -> dict[str, Any]:
        raise RuntimeError("External profiling is not implemented.")
