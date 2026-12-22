from __future__ import annotations

from threading import Lock
from typing import Any, Optional
from uuid import uuid4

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
from app.datasets.contracts import evaluate_contract, normalize_rules
from app.datasets.errors import (
    ArchivedDatasetError,
    DatasetNotFound,
    InvalidDatasetError,
    MissingLocalDataError,
    PolicyAcknowledgementError,
    ProviderUnavailableError,
    SourceNotFound,
    VersionNotFound,
)
from app.datasets.ingestion import ingest_payload
from app.datasets.inspection import TableInspection
from app.datasets.models import SECRET_KEYS
from app.datasets.preview import preview_records
from app.datasets.profiling import profile_records, unavailable_profile
from app.datasets.repository import DatasetRepository
from app.datasets.schemas import (
    CatalogStatistics,
    ColumnSchema,
    ContractCreateRequest,
    ContractSummary,
    DatasetCreateRequest,
    DatasetDetail,
    DatasetPatchRequest,
    DatasetSummary,
    PreviewRequest,
    ProvenanceSchema,
    SchemaDiff,
    SchemaResponse,
    SourceCreateRequest,
    SourcePatchRequest,
    SourceSummary,
    ValidateRequest,
    VersionSummary,
)
from app.integrations.access import source_access
from app.datasets.storage import LocalDatasetStorage
from app.security.local_identity import ROLE_RANK
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceForbidden
from app.workspaces.service import WorkspaceService
from app.workspaces.schemas import WorkspaceDetail


_TABLE_CACHE: dict[str, tuple[str, list[dict[str, Any]]]] = {}
_TABLE_CACHE_LOCK = Lock()


AGGREGATE_ONLY = "This connected source answers governed metrics only. Individual rows are not read from it."


class DatasetService:
    def __init__(self, session: Session, workspace_service: WorkspaceService, settings: Settings) -> None:
        self.session = session
        self.workspaces = workspace_service
        self.settings = settings
        self.storage = LocalDatasetStorage(settings)
        self.repo = DatasetRepository(session, self.storage, settings)

    def list_sources(self, workspace_id: str) -> list[SourceSummary]:
        workspace = self._member(workspace_id)
        return [self._source_summary(row) for row in self.repo.list_sources(workspace.id)]

    def create_source(self, workspace_id: str, payload: SourceCreateRequest) -> SourceSummary:
        workspace = self._editor(workspace_id)
        record = self._new_source(workspace.id, payload)
        return self._source_summary(record)

    def get_source(self, workspace_id: str, source_id: str) -> SourceSummary:
        workspace = self._member(workspace_id)
        return self._source_summary(self.repo.get_source(workspace.id, source_id))

    def patch_source(self, workspace_id: str, source_id: str, payload: SourcePatchRequest) -> SourceSummary:
        workspace = self._editor(workspace_id)
        row = self.repo.get_source(workspace.id, source_id)
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.description is not None:
            row.description = payload.description
        if payload.status is not None:
            row.status = payload.status
        row.updated_at = utcnow()
        return self._source_summary(row)

    def catalog(self, workspace_id: str, *, include_archived: bool = False) -> tuple[list[DatasetSummary], CatalogStatistics]:
        workspace = self._member(workspace_id)
        rows = self.repo.list_datasets(workspace.id, include_archived=True)
        summaries = [self._dataset_summary(item) for item in rows if include_archived or item.status == "active"]
        sources = self.repo.list_sources(workspace.id)
        stats = CatalogStatistics(
            dataset_count=len([item for item in rows if item.status == "active"]),
            available_count=len([item for item in summaries if item.availability == "available" and item.status == "active"]),
            registered_not_connected_count=len(
                [item for item in summaries if item.availability == "registered_not_connected" and item.status == "active"]
            ),
            archived_count=len([item for item in rows if item.status == "archived"]),
            source_count=len(sources),
        )
        visible = summaries if include_archived else [item for item in summaries if item.status == "active"]
        return visible, stats

    def get_dataset(self, workspace_id: str, dataset_id: str) -> DatasetDetail:
        workspace = self._member(workspace_id)
        row = self.repo.get_dataset(workspace.id, dataset_id)
        summary = self._dataset_summary(row)
        current = None
        warnings: list[str] = []
        if row.current_version_id:
            version = self.repo.get_version(workspace.id, row.id, row.current_version_id)
            current = self._version_summary(version, is_current=True)
            if version.availability == "missing_local_file":
                warnings.append("The registered local file is missing from application storage.")
            if version.availability == "registered_not_connected":
                reason = source_access(self.session, self.settings, version).message if version.storage_kind == "connection_asset" else None
                warnings.append(reason or "This dataset is registered but not connected. Preview and profiling are unavailable.")
            elif version.storage_kind == "connection_asset":
                warnings.append(AGGREGATE_ONLY)
        return DatasetDetail(**summary.model_dump(), current_version=current, warnings=warnings)

    def create_dataset(self, workspace_id: str, payload: DatasetCreateRequest) -> DatasetDetail:
        workspace = self._editor(workspace_id)
        if payload.source is None and payload.source_id is None:
            raise InvalidDatasetError("A source_id or source definition is required.")
        if payload.source is not None and payload.source.provider_kind == "external_reference":
            if not payload.data_policy_acknowledged:
                raise PolicyAcknowledgementError("Acknowledge the data policy before registering a dataset.")
        source = self._resolve_source(workspace.id, payload)
        dataset = self._new_dataset(workspace.id, source.id, payload)
        declared = payload.declared_columns
        version = self._register_external_version(workspace.id, dataset, payload, declared)
        dataset.current_version_id = version.id
        self.repo.touch_dataset(dataset)
        return self.get_dataset(workspace.id, dataset.id)

    def import_file(
        self,
        workspace_id: str,
        *,
        payload: DatasetCreateRequest,
        file_bytes: bytes,
        filename: str | None,
        content_type: str | None,
        source_id: str | None = None,
    ) -> DatasetDetail:
        workspace = self._editor(workspace_id)
        if not payload.data_policy_acknowledged:
            raise PolicyAcknowledgementError("Acknowledge the data policy before uploading a dataset.")
        if source_id:
            payload.source_id = source_id
        if payload.source is None and payload.source_id is None:
            payload.source = SourceCreateRequest(
                name=filename or "Local upload",
                source_type="local_upload",
                provider_kind="local_file",
                description="Authorized local file collection",
            )
        inspection = ingest_payload(file_bytes, settings=self.settings, filename=filename, content_type=content_type)
        source = self._resolve_source(workspace.id, payload)
        dataset = self._new_dataset(workspace.id, source.id, payload, format_name=inspection.format)
        version = self._persist_local_version(
            workspace.id,
            dataset,
            file_bytes,
            filename,
            inspection,
            provenance_kind="authorized_local_upload",
            provenance_notes="Authorized local upload. Application-generated storage identifier; original filename is metadata only.",
        )
        dataset.current_version_id = version.id
        dataset.format = inspection.format
        self.repo.touch_dataset(dataset)
        return self.get_dataset(workspace.id, dataset.id)

    def patch_dataset(self, workspace_id: str, dataset_id: str, payload: DatasetPatchRequest) -> DatasetDetail:
        workspace = self._editor(workspace_id)
        row = self.repo.get_dataset(workspace.id, dataset_id)
        self._require_dataset_active(row)
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.description is not None:
            row.description = payload.description
        if payload.classification is not None:
            row.classification = payload.classification
        self.repo.touch_dataset(row)
        return self.get_dataset(workspace.id, row.id)

    def archive_dataset(self, workspace_id: str, dataset_id: str) -> DatasetDetail:
        workspace = self._editor(workspace_id)
        row = self.repo.get_dataset(workspace.id, dataset_id)
        if row.status == "archived":
            raise ArchivedDatasetError("Dataset is already archived.")
        row.status = "archived"
        row.archived_at = utcnow()
        self.repo.touch_dataset(row)
        return self.get_dataset(workspace.id, row.id)

    def restore_dataset(self, workspace_id: str, dataset_id: str) -> DatasetDetail:
        workspace = self._editor(workspace_id)
        row = self.repo.get_dataset(workspace.id, dataset_id)
        if row.status != "archived":
            raise InvalidDatasetError("Dataset is not archived.")
        row.status = "active"
        row.archived_at = None
        self.repo.touch_dataset(row)
        return self.get_dataset(workspace.id, row.id)

    def list_versions(self, workspace_id: str, dataset_id: str) -> list[VersionSummary]:
        workspace = self._member(workspace_id)
        dataset = self.repo.get_dataset(workspace.id, dataset_id)
        return [
            self._version_summary(item, is_current=item.id == dataset.current_version_id)
            for item in self.repo.list_versions(dataset.id)
        ]

    def add_version(
        self,
        workspace_id: str,
        dataset_id: str,
        *,
        file_bytes: bytes,
        filename: str | None,
        content_type: str | None,
        data_policy_acknowledged: bool,
    ) -> VersionSummary:
        workspace = self._editor(workspace_id)
        if not data_policy_acknowledged:
            raise PolicyAcknowledgementError("Acknowledge the data policy before uploading a new version.")
        dataset = self.repo.get_dataset(workspace.id, dataset_id)
        self._require_dataset_active(dataset)
        source = self.repo.get_source(workspace.id, dataset.source_id)
        if source.provider_kind == "external_reference":
            raise InvalidDatasetError("External references cannot receive local file versions.")
        inspection = ingest_payload(file_bytes, settings=self.settings, filename=filename, content_type=content_type)
        version = self._persist_local_version(
            workspace.id,
            dataset,
            file_bytes,
            filename,
            inspection,
            provenance_kind="authorized_local_upload",
            provenance_notes="Additional authorized local version. Previous versions remain immutable.",
        )
        dataset.current_version_id = version.id
        dataset.format = inspection.format
        self.repo.touch_dataset(dataset)
        return self._version_summary(version, is_current=True)

    def schema(self, workspace_id: str, dataset_id: str, version_id: str | None = None) -> SchemaResponse:
        workspace = self._member(workspace_id)
        dataset, version = self._version(workspace.id, dataset_id, version_id)
        columns = [self._column_schema(item) for item in self.repo.list_columns(version.id)]
        notes = None
        if version.availability == "registered_not_connected" and not columns:
            notes = "No verified schema is available. Declared columns, if any, are historical or user-provided."
        return SchemaResponse(
            dataset_id=dataset.id,
            version_id=version.id,
            availability=version.availability,
            columns=columns,
            notes=notes,
        )

    def schema_diff(self, workspace_id: str, dataset_id: str, left_id: str, right_id: str) -> SchemaDiff:
        workspace = self._member(workspace_id)
        left = self.repo.get_version(workspace.id, dataset_id, left_id)
        right = self.repo.get_version(workspace.id, dataset_id, right_id)
        left_cols = {item.name: item for item in self.repo.list_columns(left.id)}
        right_cols = {item.name: item for item in self.repo.list_columns(right.id)}
        added = sorted(set(right_cols) - set(left_cols))
        removed = sorted(set(left_cols) - set(right_cols))
        changed = []
        for name in sorted(set(left_cols) & set(right_cols)):
            if left_cols[name].inferred_type != right_cols[name].inferred_type:
                changed.append(
                    {
                        "column": name,
                        "from": left_cols[name].inferred_type,
                        "to": right_cols[name].inferred_type,
                    }
                )
        return SchemaDiff(added=added, removed=removed, type_changed=changed)

    def profile(self, workspace_id: str, dataset_id: str, version_id: str | None = None) -> dict[str, Any]:
        workspace = self._member(workspace_id)
        dataset, version = self._version(workspace.id, dataset_id, version_id)
        existing = self.repo.get_profile(version.id)
        if existing is not None and existing.status == "missing_local_file":
            self.session.delete(existing)  # stored by earlier releases, which never recomputed it
            self.session.flush()
        elif existing is not None:
            return self._profile_payload(existing)
        if version.storage_kind == "connection_asset":
            return unavailable_profile(reason=AGGREGATE_ONLY, version_id=version.id)
        if version.availability == "registered_not_connected":
            payload = unavailable_profile(
                reason="External datasets are not connected. Profiling is not fabricated.",
                version_id=version.id,
            )
            self._store_profile(workspace.id, dataset.id, version, payload)
            return payload
        if version.availability == "missing_local_file":
            return unavailable_profile(
                reason="The local file for this version is missing. Profiling cannot run.",
                version_id=version.id,
                status="missing_local_file",
            )
        records = self._load_records(version)
        columns = [self._column_schema(item).model_dump() for item in self.repo.list_columns(version.id)]
        payload = profile_records(
            records,
            columns,
            size_bytes=version.size_bytes,
            classification=dataset.classification,  # type: ignore[arg-type]
            version_id=version.id,
        )
        self._store_profile(workspace.id, dataset.id, version, payload)
        return payload

    def preview(self, workspace_id: str, dataset_id: str, request: PreviewRequest) -> dict[str, Any]:
        workspace = self._member(workspace_id)
        _dataset, version = self._version(workspace.id, dataset_id, request.version_id)
        if version.storage_kind == "connection_asset":
            raise ProviderUnavailableError(AGGREGATE_ONLY)
        if version.availability == "registered_not_connected":
            raise ProviderUnavailableError("This dataset is registered but not connected. Preview is unavailable.")
        if version.availability == "missing_local_file":
            raise MissingLocalDataError("The local file for this version is missing.")
        records = self._load_records(version)
        columns = [self._column_schema(item).model_dump() for item in self.repo.list_columns(version.id)]
        return preview_records(
            records,
            columns,
            settings=self.settings,
            page=request.page,
            page_size=request.page_size,
            search=request.search,
            sort_by=request.sort_by,
            sort_dir=request.sort_dir,
            filters=[item.model_dump() for item in request.filters],
            selected_columns=request.columns,
        )

    def list_contracts(self, workspace_id: str, dataset_id: str) -> list[ContractSummary]:
        workspace = self._member(workspace_id)
        dataset = self.repo.get_dataset(workspace.id, dataset_id)
        contracts = []
        for row in self.repo.latest_contracts(dataset.id):
            latest = self.repo.latest_validation(row.id)
            contracts.append(
                ContractSummary(
                    id=row.id,
                    dataset_id=dataset.id,
                    name=row.name,
                    revision=row.revision,
                    rules=row.rules_json,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                    latest_validation=None if latest is None else latest.results_json,
                )
            )
        return contracts

    def create_contract(self, workspace_id: str, dataset_id: str, payload: ContractCreateRequest) -> ContractSummary:
        workspace = self._editor(workspace_id)
        dataset = self.repo.get_dataset(workspace.id, dataset_id)
        self._require_dataset_active(dataset)
        rules = normalize_rules([item.model_dump() for item in payload.rules])
        revision = self.repo.next_contract_revision(dataset.id, payload.name.strip())
        record = DataContractRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            dataset_id=dataset.id,
            name=payload.name.strip(),
            revision=revision,
            rules_json=rules,
        )
        self.repo.add_contract(record)
        return ContractSummary(
            id=record.id,
            dataset_id=dataset.id,
            name=record.name,
            revision=record.revision,
            rules=record.rules_json,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    def validate(self, workspace_id: str, dataset_id: str, payload: ValidateRequest) -> dict[str, Any]:
        workspace = self._member(workspace_id)
        dataset, version = self._version(workspace.id, dataset_id, payload.version_id)
        if ROLE_RANK.get(workspace.role or "viewer", 0) < ROLE_RANK["editor"] and payload.rules:
            raise WorkspaceForbidden("Viewers cannot submit ad-hoc contract rules.")
        if payload.contract_id:
            contract = self.repo.get_contract(workspace.id, dataset.id, payload.contract_id)
            rules = contract.rules_json
            contract_id = contract.id
        elif payload.rules:
            workspace_editor = self._editor(workspace_id)
            rules = normalize_rules([item.model_dump() for item in payload.rules])
            contract_id = None
            _ = workspace_editor
        else:
            raise InvalidDatasetError("Provide contract_id or rules to validate.")
        columns = [self._column_schema(item).model_dump() for item in self.repo.list_columns(version.id)]
        schema_only = version.storage_kind == "connection_asset"
        available = version.availability == "available" and not schema_only
        records = self._load_records(version) if available else None
        result = evaluate_contract(
            rules=rules,
            columns=columns,
            records=records,
            version_id=version.id,
            available=available,
            schema_only=schema_only,
            unavailable_reason=(
                AGGREGATE_ONLY
                if schema_only
                else "External datasets are not connected."
                if version.availability == "registered_not_connected"
                else "Local data is missing."
                if version.availability == "missing_local_file"
                else None
            ),
        )
        if contract_id:
            self.repo.add_validation(
                DataContractValidationRecord(
                    id=result["id"],
                    workspace_id=workspace.id,
                    contract_id=contract_id,
                    version_id=version.id,
                    results_json=result,
                )
            )
        result["contract_id"] = contract_id
        result["dataset_id"] = dataset.id
        return result

    def seed_import(
        self,
        workspace_id: str,
        *,
        seed_key: str,
        name: str,
        slug: str,
        description: str,
        source: SourceCreateRequest,
        source_seed_key: str,
        file_bytes: bytes,
        filename: str,
        classification: str = "internal",
        provenance_kind: str = "synthetic_demo",
        provenance_notes: str = "Deterministic synthetic fixture.",
        dataset_id: str | None = None,
        source_id: str | None = None,
    ) -> DatasetRecord:
        existing = self.repo.get_dataset_by_seed(workspace_id, seed_key)
        if existing is not None:
            return existing
        source_row = self.repo.get_source_by_seed(workspace_id, source_seed_key)
        if source_row is None:
            source_row = self._new_source(
                workspace_id,
                source,
                seed_key=source_seed_key,
                source_id=source_id,
            )
        inspection = ingest_payload(file_bytes, settings=self.settings, filename=filename)
        dataset = DatasetRecord(
            id=dataset_id or str(uuid4()),
            workspace_id=workspace_id,
            source_id=source_row.id,
            name=name,
            slug=slug,
            description=description,
            format=inspection.format,
            classification=classification,
            status="active",
            seed_key=seed_key,
        )
        self.repo.add_dataset(dataset)
        version = self._persist_local_version(
            workspace_id,
            dataset,
            file_bytes,
            filename,
            inspection,
            provenance_kind=provenance_kind,
            provenance_notes=provenance_notes,
        )
        dataset.current_version_id = version.id
        self.repo.touch_dataset(dataset)
        return dataset

    def seed_external_dataset(
        self,
        workspace_id: str,
        *,
        seed_key: str,
        name: str,
        slug: str,
        description: str,
        source: SourceCreateRequest,
        source_seed_key: str,
        format_name: str,
        declared_columns: list[dict[str, Any]],
        provenance_notes: str,
        dataset_id: str | None = None,
        source_id: str | None = None,
    ) -> DatasetRecord:
        existing = self.repo.get_dataset_by_seed(workspace_id, seed_key)
        if existing is not None:
            return existing
        source_row = self.repo.get_source_by_seed(workspace_id, source_seed_key)
        if source_row is None:
            source_row = self._new_source(
                workspace_id,
                source,
                seed_key=source_seed_key,
                source_id=source_id,
            )
        dataset = DatasetRecord(
            id=dataset_id or str(uuid4()),
            workspace_id=workspace_id,
            source_id=source_row.id,
            name=name,
            slug=slug,
            description=description,
            format=format_name,
            classification="internal",
            status="active",
            seed_key=seed_key,
        )
        self.repo.add_dataset(dataset)
        version = DatasetVersionRecord(
            id=str(uuid4()),
            workspace_id=workspace_id,
            dataset_id=dataset.id,
            version_number=1,
            schema_version=1,
            content_hash=None,
            size_bytes=None,
            row_count=None,
            column_count=len(declared_columns) if declared_columns else None,
            storage_kind="none",
            storage_key=None,
            original_filename=None,
            provenance_kind="historical_documented",
            provenance_json={"notes": provenance_notes, "connected": False},
            validation_status="not_applicable",
            availability="registered_not_connected",
        )
        self.repo.add_version(version)
        for index, column in enumerate(declared_columns):
            self.session.add(
                DatasetColumnRecord(
                    id=str(uuid4()),
                    workspace_id=workspace_id,
                    version_id=version.id,
                    ordinal=index,
                    name=column["name"],
                    original_type=column.get("original_type"),
                    inferred_type=column.get("inferred_type") or "unknown",
                    inference_origin="declared",
                    nullable=column.get("nullable"),
                    description=column.get("description"),
                    potential_identifier=bool(column.get("potential_identifier")),
                    inference_confidence=None,
                    inference_notes="Declared from historical documentation. Not verified against live files.",
                )
            )
        dataset.current_version_id = version.id
        self.repo.touch_dataset(dataset)
        return dataset

    def _new_source(
        self,
        workspace_id: str,
        payload: SourceCreateRequest,
        *,
        seed_key: str | None = None,
        source_id: str | None = None,
    ) -> DataSourceRecord:
        configuration = dict(payload.configuration)
        if payload.external is not None:
            configuration["external"] = payload.external.model_dump(by_alias=True)
        self._assert_safe_config(configuration)
        record = DataSourceRecord(
            id=source_id or str(uuid4()),
            workspace_id=workspace_id,
            name=payload.name.strip(),
            description=payload.description,
            source_type=payload.source_type,
            provider_kind=payload.provider_kind,
            configuration_json=configuration,
            seed_key=seed_key,
        )
        return self.repo.add_source(record)

    def _new_dataset(
        self,
        workspace_id: str,
        source_id: str,
        payload: DatasetCreateRequest,
        format_name: str | None = None,
    ) -> DatasetRecord:
        slug = payload.slug or _slugify(payload.name)
        record = DatasetRecord(
            id=str(uuid4()),
            workspace_id=workspace_id,
            source_id=source_id,
            name=payload.name.strip(),
            slug=slug,
            description=payload.description,
            format=format_name or payload.format,
            classification=payload.classification,
            status="active",
        )
        return self.repo.add_dataset(record)

    def _resolve_source(self, workspace_id: str, payload: DatasetCreateRequest) -> DataSourceRecord:
        if payload.source_id:
            source = self.repo.get_source(workspace_id, payload.source_id)
            return source
        if payload.source is None:
            raise SourceNotFound("Source is required.")
        return self._new_source(workspace_id, payload.source)

    def _register_external_version(
        self,
        workspace_id: str,
        dataset: DatasetRecord,
        payload: DatasetCreateRequest,
        declared: list[Any],
    ) -> DatasetVersionRecord:
        source = self.repo.get_source(workspace_id, dataset.source_id)
        if source.provider_kind != "external_reference":
            raise InvalidDatasetError("Metadata-only registration is limited to external references. Upload a file for local datasets.")
        columns = [item.model_dump() if hasattr(item, "model_dump") else item for item in declared]
        version = DatasetVersionRecord(
            id=str(uuid4()),
            workspace_id=workspace_id,
            dataset_id=dataset.id,
            version_number=self.repo.next_version_number(dataset.id),
            schema_version=1,
            content_hash=None,
            size_bytes=None,
            row_count=None,
            column_count=len(columns) if columns else None,
            storage_kind="none",
            provenance_kind="external_unverified",
            provenance_json={
                "notes": "Registered external reference. Connectivity is not implemented in Sprint 03.",
                "connected": False,
            },
            validation_status="not_applicable",
            availability="registered_not_connected",
        )
        self.repo.add_version(version)
        for index, column in enumerate(columns):
            declared_type = column.get("declared_type") or "unknown"
            self.session.add(
                DatasetColumnRecord(
                    id=str(uuid4()),
                    workspace_id=workspace_id,
                    version_id=version.id,
                    ordinal=index,
                    name=column["name"],
                    original_type=declared_type,
                    inferred_type=declared_type if declared_type in {"string", "integer", "decimal", "boolean", "date", "timestamp"} else "unknown",
                    inference_origin="declared",
                    nullable=column.get("nullable"),
                    description=column.get("description"),
                    potential_identifier=False,
                    inference_notes="User-declared. Not inferred from live data.",
                )
            )
        return version

    def _persist_local_version(
        self,
        workspace_id: str,
        dataset: DatasetRecord,
        file_bytes: bytes,
        filename: str | None,
        inspection: TableInspection,
        *,
        provenance_kind: str,
        provenance_notes: str,
    ) -> DatasetVersionRecord:
        storage_key = None
        digest = None
        size = None
        try:
            storage_key, digest, size = self.storage.write_bytes(workspace_id, file_bytes, filename_hint=filename)
            version = DatasetVersionRecord(
                id=str(uuid4()),
                workspace_id=workspace_id,
                dataset_id=dataset.id,
                version_number=self.repo.next_version_number(dataset.id),
                schema_version=1,
                content_hash=digest,
                size_bytes=size,
                row_count=inspection.row_count,
                column_count=inspection.column_count,
                storage_kind="local_file",
                storage_key=storage_key,
                original_filename=_safe_filename(filename),
                provenance_kind=provenance_kind,
                provenance_json={
                    "notes": provenance_notes,
                    "format": inspection.format,
                    "encoding": inspection.encoding,
                    "delimiter": inspection.delimiter,
                    "warnings": inspection.warnings,
                },
                validation_status="accepted",
                availability="available",
            )
            self.repo.add_version(version)
            for column in inspection.columns:
                self.session.add(
                    DatasetColumnRecord(
                        id=str(uuid4()),
                        workspace_id=workspace_id,
                        version_id=version.id,
                        ordinal=column.ordinal,
                        name=column.name,
                        original_type=column.original_type,
                        inferred_type=column.inferred_type,
                        inference_origin=column.inference_origin,
                        nullable=column.nullable,
                        description=column.description,
                        potential_identifier=column.potential_identifier,
                        inference_confidence=column.inference_confidence,
                        inference_notes=column.inference_notes,
                    )
                )
            self.session.flush()
            return version
        except Exception:
            if storage_key:
                self.storage.delete(workspace_id, storage_key)
            raise

    def _load_records(self, version: DatasetVersionRecord) -> list[dict[str, Any]]:
        if version.storage_kind != "local_file" or not version.storage_key:
            raise ProviderUnavailableError("No local records are stored for this version.")
        if not self.storage.exists(version.workspace_id, version.storage_key):
            raise MissingLocalDataError("The local file for this version is missing.")
        cache_key = f"{version.workspace_id}:{version.id}"
        cached = _TABLE_CACHE.get(cache_key)
        if cached and cached[0] == (version.content_hash or ""):
            return cached[1]
        payload = self.storage.read_bytes(version.workspace_id, version.storage_key)
        inspection = ingest_payload(
            payload,
            settings=self.settings,
            filename=version.original_filename,
        )
        with _TABLE_CACHE_LOCK:
            _TABLE_CACHE[cache_key] = (version.content_hash or "", inspection.rows)
            while len(_TABLE_CACHE) > 1 and sum(len(rows) for _, rows in _TABLE_CACHE.values()) > 3 * self.settings.max_tabular_rows:
                _TABLE_CACHE.pop(next(iter(_TABLE_CACHE)))
        return inspection.rows

    def try_load_records(
        self, workspace_id: str, dataset_id: str, version_id: str
    ) -> tuple[str, list[dict[str, Any]] | None]:
        """Bounded local records when available. Unconnected data returns None, never fabricated rows."""
        self._member(workspace_id)
        version = self.repo.get_version(workspace_id, dataset_id, version_id)
        if version.workspace_id != workspace_id:
            raise VersionNotFound("Dataset version not found for this dataset.")
        if version.storage_kind == "connection_asset" and version.availability == "available":
            return "aggregate_only", None
        if version.availability == "registered_not_connected" or version.storage_kind != "local_file":
            return version.availability, None
        try:
            return "available", self._load_records(version)
        except MissingLocalDataError:
            return "missing_local_file", None
        except ProviderUnavailableError:
            return version.availability or "unavailable", None

    def _store_profile(self, workspace_id: str, dataset_id: str, version: DatasetVersionRecord, payload: dict[str, Any]) -> None:
        from datetime import datetime

        computed = payload.get("computed_at")
        computed_at = utcnow()
        if isinstance(computed, str):
            computed_at = datetime.fromisoformat(computed.replace("Z", "+00:00"))
        self.repo.add_profile(
            DataProfileRecord(
                id=str(uuid4()),
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                version_id=version.id,
                status=payload["status"],
                scope=payload.get("scope") or "none",
                statistics_kind=payload.get("statistics_kind") or "unavailable",
                computed_at=computed_at,
                row_count=payload.get("row_count"),
                column_count=payload.get("column_count"),
                size_bytes=payload.get("size_bytes"),
                missing_value_count=payload.get("missing_value_count"),
                duplicate_row_count=payload.get("duplicate_row_count"),
                payload_json=payload,
            )
        )

    def _profile_payload(self, row: DataProfileRecord) -> dict[str, Any]:
        payload = dict(row.payload_json)
        payload.update(
            {
                "status": row.status,
                "scope": row.scope,
                "statistics_kind": row.statistics_kind,
                "row_count": row.row_count,
                "column_count": row.column_count,
                "size_bytes": row.size_bytes,
                "missing_value_count": row.missing_value_count,
                "duplicate_row_count": row.duplicate_row_count,
                "version_id": row.version_id,
            }
        )
        return payload

    def _version(self, workspace_id: str, dataset_id: str, version_id: str | None) -> tuple[DatasetRecord, DatasetVersionRecord]:
        dataset = self.repo.get_dataset(workspace_id, dataset_id)
        if version_id:
            version = self.repo.get_version(workspace_id, dataset.id, version_id)
        else:
            if not dataset.current_version_id:
                raise VersionNotFound("Dataset has no versions.")
            version = self.repo.get_version(workspace_id, dataset.id, dataset.current_version_id)
        return dataset, version

    def _member(self, workspace_id: str) -> WorkspaceDetail:
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str) -> WorkspaceDetail:
        detail = self.workspaces.get(workspace_id)
        if detail.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        if ROLE_RANK.get(detail.role or "viewer", 0) < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Local identity is not authorized for this workspace operation.")
        return detail

    def _require_dataset_active(self, row: DatasetRecord) -> None:
        if row.status == "archived":
            raise ArchivedDatasetError("Archived datasets cannot be modified until restored.")

    def _source_summary(self, row: DataSourceRecord) -> SourceSummary:
        return SourceSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            name=row.name,
            description=row.description,
            source_type=row.source_type,
            provider_kind=row.provider_kind,
            configuration_version=row.configuration_version,
            configuration=row.configuration_json,
            status=row.status,
            created_at=row.created_at,
            updated_at=row.updated_at,
            dataset_count=self.repo.source_dataset_count(row.id),
        )

    def _dataset_summary(self, row: DatasetRecord) -> DatasetSummary:
        source = self.repo.get_source(row.workspace_id, row.source_id)
        version = None
        if row.current_version_id:
            try:
                version = self.repo.get_version(row.workspace_id, row.id, row.current_version_id)
            except VersionNotFound:
                version = None
        return DatasetSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            source_id=row.source_id,
            source_name=source.name,
            name=row.name,
            slug=row.slug,
            description=row.description,
            format=row.format,
            classification=row.classification,
            status=row.status,
            availability=version.availability if version else "unavailable",
            provenance_kind=version.provenance_kind if version else "unavailable",
            current_version_id=row.current_version_id,
            current_version_number=version.version_number if version else None,
            row_count=version.row_count if version else None,
            column_count=version.column_count if version else None,
            created_at=row.created_at,
            updated_at=row.updated_at,
            archived_at=row.archived_at,
        )

    def _version_summary(self, row: DatasetVersionRecord, *, is_current: bool) -> VersionSummary:
        reference = None
        if row.storage_key:
            reference = self.storage.opaque_reference(row.storage_key)
        return VersionSummary(
            id=row.id,
            version_number=row.version_number,
            schema_version=row.schema_version,
            content_hash=row.content_hash,
            size_bytes=row.size_bytes,
            row_count=row.row_count,
            column_count=row.column_count,
            storage_reference=reference,
            original_filename=row.original_filename,
            provenance=ProvenanceSchema(
                kind=row.provenance_kind,
                notes=str(row.provenance_json.get("notes") or ""),
                details={k: v for k, v in row.provenance_json.items() if k != "notes"},
            ),
            validation_status=row.validation_status,
            availability=row.availability,
            created_at=row.created_at,
            is_current=is_current,
        )

    def _column_schema(self, row: DatasetColumnRecord) -> ColumnSchema:
        return ColumnSchema(
            id=row.id,
            name=row.name,
            ordinal=row.ordinal,
            original_type=row.original_type,
            inferred_type=row.inferred_type,
            inference_origin=row.inference_origin,
            nullable=row.nullable,
            description=row.description,
            potential_identifier=row.potential_identifier,
            inference_confidence=row.inference_confidence,
            inference_notes=row.inference_notes,
        )

    @staticmethod
    def _assert_safe_config(configuration: dict[str, Any]) -> None:
        def walk(value: Any, key: str | None = None) -> None:
            if key and key.lower() in SECRET_KEYS:
                raise InvalidDatasetError("Configuration must not include secrets.")
            if isinstance(value, dict):
                for child_key, child in value.items():
                    walk(child, str(child_key))
            elif isinstance(value, list):
                for child in value:
                    walk(child, key)
            elif isinstance(value, str):
                lowered = value.lower()
                if "http://" in lowered or "https://" in lowered or "sig=" in lowered:
                    raise InvalidDatasetError("Configuration must not include URLs or signed tokens.")

        walk(configuration)


def _slugify(value: str) -> str:
    import re

    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")[:64]
    return slug or "dataset"


def _safe_filename(name: str | None) -> str | None:
    if not name:
        return None
    base = name.replace("\\", "/").split("/")[-1]
    return base[:255]
