from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import (
    DataContractRecord,
    DataContractValidationRecord,
    DataProfileRecord,
    DataSourceRecord,
    DatasetColumnRecord,
    DatasetRecord,
    DatasetVersionRecord,
    utcnow,
)
from app.datasets.errors import DatasetNotFound, DuplicateDatasetSlugError, SourceNotFound, VersionNotFound
from app.datasets.storage import LocalDatasetStorage
from app.integrations.access import source_access


class DatasetRepository:
    def __init__(self, session: Session, storage: LocalDatasetStorage, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.storage = storage

    def _with_current_availability(self, row: DatasetVersionRecord) -> DatasetVersionRecord:
        """Checked on every read, so data becomes available again when storage returns."""
        if row.storage_kind == "local_file" and row.storage_key:
            present = self.storage.exists(row.workspace_id, row.storage_key)
            row.availability = "available" if present else "missing_local_file"
        elif row.storage_kind == "connection_asset":
            reachable = source_access(self.session, self.settings, row).code is None
            row.availability = "available" if reachable else "registered_not_connected"
        return row

    def list_sources(self, workspace_id: str) -> list[DataSourceRecord]:
        stmt = (
            select(DataSourceRecord)
            .where(DataSourceRecord.workspace_id == workspace_id)
            .order_by(DataSourceRecord.name.asc())
        )
        return list(self.session.scalars(stmt))

    def get_source(self, workspace_id: str, source_id: str) -> DataSourceRecord:
        row = self.session.get(DataSourceRecord, source_id)
        if row is None or row.workspace_id != workspace_id:
            raise SourceNotFound("Data source not found in this workspace.")
        return row

    def get_source_by_seed(self, workspace_id: str, seed_key: str) -> Optional[DataSourceRecord]:
        return self.session.scalar(
            select(DataSourceRecord).where(
                DataSourceRecord.workspace_id == workspace_id,
                DataSourceRecord.seed_key == seed_key,
            )
        )

    def add_source(self, record: DataSourceRecord) -> DataSourceRecord:
        self.session.add(record)
        self.session.flush()
        return record

    def source_dataset_count(self, source_id: str) -> int:
        return int(
            self.session.scalar(select(func.count()).select_from(DatasetRecord).where(DatasetRecord.source_id == source_id))
            or 0
        )

    def list_datasets(self, workspace_id: str, *, include_archived: bool = False) -> list[DatasetRecord]:
        stmt = select(DatasetRecord).where(DatasetRecord.workspace_id == workspace_id).order_by(DatasetRecord.name.asc())
        if not include_archived:
            stmt = stmt.where(DatasetRecord.status == "active")
        return list(self.session.scalars(stmt))

    def get_dataset(self, workspace_id: str, dataset_id: str) -> DatasetRecord:
        row = self.session.get(DatasetRecord, dataset_id)
        if row is None or row.workspace_id != workspace_id:
            raise DatasetNotFound("Dataset not found in this workspace.")
        return row

    def get_dataset_by_slug(self, workspace_id: str, slug: str) -> Optional[DatasetRecord]:
        return self.session.scalar(
            select(DatasetRecord).where(DatasetRecord.workspace_id == workspace_id, DatasetRecord.slug == slug)
        )

    def get_dataset_by_seed(self, workspace_id: str, seed_key: str) -> Optional[DatasetRecord]:
        return self.session.scalar(
            select(DatasetRecord).where(
                DatasetRecord.workspace_id == workspace_id,
                DatasetRecord.seed_key == seed_key,
            )
        )

    def add_dataset(self, record: DatasetRecord) -> DatasetRecord:
        existing = self.get_dataset_by_slug(record.workspace_id, record.slug)
        if existing is not None:
            raise DuplicateDatasetSlugError(f"Dataset slug '{record.slug}' is already used in this workspace.")
        self.session.add(record)
        self.session.flush()
        return record

    def touch_dataset(self, record: DatasetRecord) -> None:
        record.updated_at = utcnow()

    def list_versions(self, dataset_id: str) -> list[DatasetVersionRecord]:
        stmt = (
            select(DatasetVersionRecord)
            .where(DatasetVersionRecord.dataset_id == dataset_id)
            .order_by(DatasetVersionRecord.version_number.asc())
        )
        return [self._with_current_availability(row) for row in self.session.scalars(stmt)]

    def get_version(self, workspace_id: str, dataset_id: str, version_id: str) -> DatasetVersionRecord:
        row = self.session.get(DatasetVersionRecord, version_id)
        if row is None or row.workspace_id != workspace_id or row.dataset_id != dataset_id:
            raise VersionNotFound("Dataset version not found for this dataset.")
        return self._with_current_availability(row)

    def next_version_number(self, dataset_id: str) -> int:
        current = self.session.scalar(
            select(func.max(DatasetVersionRecord.version_number)).where(DatasetVersionRecord.dataset_id == dataset_id)
        )
        return int(current or 0) + 1

    def add_version(self, record: DatasetVersionRecord) -> DatasetVersionRecord:
        self.session.add(record)
        self.session.flush()
        return record

    def get_column(self, workspace_id: str, column_id: str) -> DatasetColumnRecord:
        row = self.session.get(DatasetColumnRecord, column_id)
        if row is None or row.workspace_id != workspace_id:
            raise VersionNotFound("Dataset column not found in this workspace.")
        return row

    def list_columns(self, version_id: str) -> list[DatasetColumnRecord]:
        stmt = (
            select(DatasetColumnRecord)
            .where(DatasetColumnRecord.version_id == version_id)
            .order_by(DatasetColumnRecord.ordinal.asc())
        )
        return list(self.session.scalars(stmt))

    def get_profile(self, version_id: str) -> Optional[DataProfileRecord]:
        return self.session.scalar(select(DataProfileRecord).where(DataProfileRecord.version_id == version_id))

    def add_profile(self, record: DataProfileRecord) -> DataProfileRecord:
        self.session.add(record)
        self.session.flush()
        return record

    def list_contracts(self, dataset_id: str) -> list[DataContractRecord]:
        stmt = (
            select(DataContractRecord)
            .where(DataContractRecord.dataset_id == dataset_id)
            .order_by(DataContractRecord.name.asc(), DataContractRecord.revision.desc())
        )
        return list(self.session.scalars(stmt))

    def latest_contracts(self, dataset_id: str) -> list[DataContractRecord]:
        rows = self.list_contracts(dataset_id)
        latest: dict[str, DataContractRecord] = {}
        for row in rows:
            current = latest.get(row.name)
            if current is None or row.revision > current.revision:
                latest[row.name] = row
        return list(latest.values())

    def get_contract(self, workspace_id: str, dataset_id: str, contract_id: str) -> DataContractRecord:
        row = self.session.get(DataContractRecord, contract_id)
        if row is None or row.workspace_id != workspace_id or row.dataset_id != dataset_id:
            raise DatasetNotFound("Data contract not found in this dataset.")
        return row

    def next_contract_revision(self, dataset_id: str, name: str) -> int:
        current = self.session.scalar(
            select(func.max(DataContractRecord.revision)).where(
                DataContractRecord.dataset_id == dataset_id,
                DataContractRecord.name == name,
            )
        )
        return int(current or 0) + 1

    def add_contract(self, record: DataContractRecord) -> DataContractRecord:
        self.session.add(record)
        self.session.flush()
        return record

    def latest_validation(self, contract_id: str) -> Optional[DataContractValidationRecord]:
        return self.session.scalar(
            select(DataContractValidationRecord)
            .where(DataContractValidationRecord.contract_id == contract_id)
            .order_by(DataContractValidationRecord.evaluated_at.desc())
        )

    def add_validation(self, record: DataContractValidationRecord) -> DataContractValidationRecord:
        self.session.add(record)
        self.session.flush()
        return record
