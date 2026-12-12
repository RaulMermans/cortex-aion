"""Idempotent operational catalog seed. Does not invent live Azure telemetry."""
from __future__ import annotations

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.datasets.schemas import ContractCreateRequest, ContractRuleInput, ValidateRequest
from app.datasets.service import DatasetService
from app.db.models import (
    DatasetRecord,
    DatasetVersionRecord,
    FreshnessPolicyRecord,
    OperationalObservationRecord,
    PipelineDefinitionRecord,
    PipelineRunRecord,
    WorkspaceRecord,
    utcnow,
)
from app.modules.registry import validate_enabled_modules
from app.operations.evidence import (
    CONSOLIDATED_CUSTOMERS,
    CONTENT_COMPARISON_PASS,
    CONTENT_COMPARISON_TOTAL,
    CORE_QUALITY_ASSERTIONS_PASS,
    CORE_QUALITY_ASSERTIONS_TOTAL,
    DOCUMENTED_VALIDATION_DATE,
    EXACT_DUPLICATE_LINES,
    HISTORICAL_PERIOD,
    INTERPRETATION,
    NOTEBOOK_SOURCE,
    ORIGINAL_TRANSACTION_LINES,
    QUARANTINED_LINES,
    README_SOURCE,
    RECONCILIATION_IDENTITY,
    SILVER_TRANSACTION_LINES,
    historical_observations,
)
from app.security.local_identity import LocalIdentity
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID
from app.workspaces.schemas import WorkspaceConfiguration
from app.workspaces.service import WorkspaceService

OPS_MODULES = ("data.pipelines", "data.quality")
LAKEHOUSE_ID = "a1e0c0de-0007-4000-8000-000000000001"
ADF_ID = "a1e0c0de-0007-4000-8000-000000000002"
HISTORICAL_RUN_ID = "a1e0c0de-0007-4000-8000-000000000011"
HORIZON_ONBOARD_ID = "a1e0c0de-0007-4000-8000-000000000101"
HORIZON_SYNTH_ID = "a1e0c0de-0007-4000-8000-000000000102"
HORIZON_ONBOARD_RUN_ID = "a1e0c0de-0007-4000-8000-000000000111"
HORIZON_SYNTH_RUN_ID = "a1e0c0de-0007-4000-8000-000000000112"


def seed_operations(session: Session, identity: LocalIdentity, settings: Settings) -> None:
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    _enable_modules_once(session, RETAILSUR_ID)
    _enable_modules_once(session, HORIZON_ID)
    _seed_retailsur(session)
    _seed_horizon(session, datasets)


OPS_MODULES_FLAG = "ops_modules_initialized"


def _enable_modules_once(session: Session, workspace_id: str) -> None:
    """Enable pipeline/quality modules only on first initialization.

    Existing workspaces keep explicit user configuration. Repeated seeding never
    reactivates modules the user disabled.
    """
    row = session.get(WorkspaceRecord, workspace_id)
    if row is None:
        return
    configuration = WorkspaceConfiguration.model_validate(row.configuration_json)
    if configuration.metadata.get(OPS_MODULES_FLAG) == "1":
        return
    already_seeded = session.scalar(
        select(PipelineDefinitionRecord.id).where(PipelineDefinitionRecord.workspace_id == workspace_id).limit(1)
    )
    if already_seeded is None:
        missing = [item for item in OPS_MODULES if item not in configuration.enabled_modules]
        if missing:
            configuration.enabled_modules = validate_enabled_modules([*configuration.enabled_modules, *missing])
    configuration.metadata[OPS_MODULES_FLAG] = "1"
    row.configuration_json = configuration.model_dump()
    row.updated_at = utcnow()


def _seed_retailsur(session: Session) -> None:
    if session.get(WorkspaceRecord, RETAILSUR_ID) is None:
        return
    topology = {
        "nodes": [
            {"id": "source", "label": "Source files", "kind": "source", "description": "Documented raw extracts (ventas, productos, tiendas, CRM/ERP)."},
            {"id": "ingestion", "label": "Ingestion", "kind": "ingestion"},
            {"id": "bronze", "label": "Bronze", "kind": "bronze"},
            {"id": "transformation", "label": "Transformation", "kind": "transformation"},
            {"id": "silver", "label": "Silver", "kind": "silver"},
            {"id": "validation", "label": "Validation", "kind": "validation"},
            {"id": "gold", "label": "Gold", "kind": "gold"},
            {"id": "published", "label": "Published assets", "kind": "asset", "description": "Documented Gold tables. Not served by this app."},
        ],
        "edges": [
            {"id": "e1", "source": "source", "target": "ingestion", "dependency_type": "declared_pipeline"},
            {"id": "e2", "source": "ingestion", "target": "bronze", "dependency_type": "declared_pipeline"},
            {"id": "e3", "source": "bronze", "target": "transformation", "dependency_type": "declared_pipeline"},
            {"id": "e4", "source": "transformation", "target": "silver", "dependency_type": "declared_pipeline"},
            {"id": "e5", "source": "silver", "target": "validation", "dependency_type": "declared_pipeline"},
            {"id": "e6", "source": "validation", "target": "gold", "dependency_type": "declared_pipeline"},
            {"id": "e7", "source": "gold", "target": "published", "dependency_type": "declared_pipeline"},
        ],
        "notes": [
            "Topology is the documented lakehouse definition. It is not a live run.",
            "Bronze/Silver/Gold is this enterprise's architecture, not a platform requirement.",
        ],
    }
    _upsert_pipeline(
        session,
        workspace_id=RETAILSUR_ID,
        pipeline_id=LAKEHOUSE_ID,
        seed_key="retailsur:pipeline:lakehouse",
        name="RetailSur lakehouse workflow",
        description="Documented Databricks Bronze/Silver/Gold workflow for the October 2026 historical extract.",
        provider_kind="azure_databricks",
        category="lakehouse_transformation",
        external_reference=NOTEBOOK_SOURCE,
        source_assets=[
            {"kind": "dataset", "id": "a1e0c0de-0003-4000-8000-000000000101", "name": "Ventas 2026-10", "slug": "ventas-2026-10"},
        ],
        output_assets=[
            {"kind": "table", "name": "silver_ventas", "notes": "Documented Silver sales. Not connected."},
            {"kind": "table", "name": "quarantine_ventas", "notes": "Documented quarantine table. Rows are not accessible."},
            {"kind": "table", "name": "gold_facturacion_diaria", "notes": "Documented Gold. Metrics are not served."},
        ],
        topology=topology,
        provenance_kind="historical_documented",
        provenance={
            "source": f"{README_SOURCE}; {NOTEBOOK_SOURCE}",
            "notes": "Historical documented process. Azure is not connected.",
            "period": HISTORICAL_PERIOD,
            "documented_validation_date": DOCUMENTED_VALIDATION_DATE,
            "limitations": [INTERPRETATION],
        },
    )
    _upsert_pipeline(
        session,
        workspace_id=RETAILSUR_ID,
        pipeline_id=ADF_ID,
        seed_key="retailsur:pipeline:adf-reference",
        name="Azure Data Factory monitoring reference",
        description="Placeholder for future ADF run telemetry. No factory is queried.",
        provider_kind="azure_data_factory",
        category="azure_data_factory",
        external_reference="azure/adf",
        source_assets=[],
        output_assets=[],
        topology={
            "nodes": [{"id": "adf", "label": "ADF pipeline (unconnected)", "kind": "source"}],
            "edges": [],
            "notes": ["No ADF runs are available. This is a catalog reference only."],
        },
        provenance_kind="unavailable",
        provenance={
            "source": None,
            "notes": "Live ADF monitoring is not implemented.",
            "limitations": ["Do not treat this reference as a healthy Azure connection."],
        },
    )
    unknown_stages = [
        {"node_id": item["id"], "label": item["label"], "status": "unknown", "notes": "No stage-level evidence in the historical record."}
        for item in topology["nodes"]
    ]
    _upsert_run(
        session,
        run_id=HISTORICAL_RUN_ID,
        workspace_id=RETAILSUR_ID,
        pipeline_id=LAKEHOUSE_ID,
        run_key="retailsur-historical-2026-10",
        status="succeeded",
        started_at=None,
        completed_at=None,
        duration_ms=None,
        stages=unknown_stages,
        input_stats={"original_transaction_lines": ORIGINAL_TRANSACTION_LINES},
        output_stats={
            "silver_transaction_lines": SILVER_TRANSACTION_LINES,
            "quarantined_lines": QUARANTINED_LINES,
            "duplicates_removed": EXACT_DUPLICATE_LINES,
            "consolidated_customers": CONSOLIDATED_CUSTOMERS,
        },
        quality=[
            {
                "title": "Core quality assertions",
                "passed": CORE_QUALITY_ASSERTIONS_PASS,
                "total": CORE_QUALITY_ASSERTIONS_TOTAL,
                "provenance": "historical_documented",
            },
            {
                "title": "Content comparison",
                "passed": CONTENT_COMPARISON_PASS,
                "total": CONTENT_COMPARISON_TOTAL,
                "provenance": "historical_documented",
            },
        ],
        limitations=[
            "Start, completion and duration are unknown; they were not retained as run logs.",
            "A historical success does not establish that the pipeline is currently healthy.",
            INTERPRETATION,
        ],
        provenance_kind="historical_documented",
        provenance={"source": f"{README_SOURCE}; {NOTEBOOK_SOURCE}", "notes": RECONCILIATION_IDENTITY},
        source_reference=NOTEBOOK_SOURCE,
    )
    for item in historical_observations():
        existing = session.scalar(
            select(OperationalObservationRecord).where(
                OperationalObservationRecord.workspace_id == RETAILSUR_ID,
                OperationalObservationRecord.seed_key == item["seed_key"],
            )
        )
        if existing is not None:
            continue
        session.add(
            OperationalObservationRecord(
                id=str(uuid4()),
                workspace_id=RETAILSUR_ID,
                category=str(item["category"]),
                resource_kind="pipeline",
                resource_id=LAKEHOUSE_ID,
                severity="info",
                title=str(item["title"]),
                description=str(item["description"]),
                observed_at=None,
                value_json={
                    "value": item.get("value"),
                    "denominator": item.get("denominator"),
                    "unit": item.get("unit"),
                    "identity": RECONCILIATION_IDENTITY,
                },
                provenance_kind="historical_documented",
                evidence_reference=f"{README_SOURCE}; {NOTEBOOK_SOURCE}",
                seed_key=str(item["seed_key"]),
            )
        )


def _seed_horizon(session: Session, datasets: DatasetService) -> None:
    if session.get(WorkspaceRecord, HORIZON_ID) is None:
        return
    versions = list(
        session.scalars(select(DatasetVersionRecord).where(DatasetVersionRecord.workspace_id == HORIZON_ID))
    )
    first = min((item.created_at for item in versions), default=None)
    last = max((item.created_at for item in versions), default=None)
    dataset_rows = list(session.scalars(select(DatasetRecord).where(DatasetRecord.workspace_id == HORIZON_ID)))
    source_assets = [{"kind": "dataset", "id": item.id, "name": item.name, "slug": item.slug} for item in dataset_rows]
    _upsert_pipeline(
        session,
        workspace_id=HORIZON_ID,
        pipeline_id=HORIZON_ONBOARD_ID,
        seed_key="horizon:pipeline:local-onboarding",
        name="Local dataset onboarding",
        description="Actual Cortex Aion import of the synthetic Horizon fixtures. Not an Azure pipeline.",
        provider_kind="local_application",
        category="local_onboarding",
        external_reference=None,
        source_assets=source_assets,
        output_assets=source_assets,
        topology={
            "nodes": [
                {"id": "source", "label": "Synthetic fixtures", "kind": "source"},
                {"id": "ingestion", "label": "Local import", "kind": "ingestion"},
                {"id": "schema", "label": "Schema inspection", "kind": "validation"},
                {"id": "profile", "label": "Profile", "kind": "validation"},
                {"id": "published", "label": "Data Hub datasets", "kind": "asset"},
            ],
            "edges": [
                {"id": "e1", "source": "source", "target": "ingestion", "dependency_type": "physical_processing"},
                {"id": "e2", "source": "ingestion", "target": "schema", "dependency_type": "physical_processing"},
                {"id": "e3", "source": "schema", "target": "profile", "dependency_type": "physical_processing"},
                {"id": "e4", "source": "profile", "target": "published", "dependency_type": "physical_processing"},
            ],
            "notes": ["Stages reflect local application operations, not a lakehouse medallion."],
        },
        provenance_kind="locally_observed",
        provenance={"notes": "Derived from seeded dataset versions in this workspace."},
    )
    observed_stages = [
        {"node_id": "source", "label": "Synthetic fixtures", "status": "succeeded", "notes": "Generated by app.datasets.horizon."},
        {"node_id": "ingestion", "label": "Local import", "status": "succeeded"},
        {"node_id": "schema", "label": "Schema inspection", "status": "succeeded"},
        {"node_id": "profile", "label": "Profile", "status": "unknown", "notes": "Profiles are computed on demand in Data Hub."},
        {"node_id": "published", "label": "Data Hub datasets", "status": "succeeded"},
    ]
    _upsert_run(
        session,
        run_id=HORIZON_ONBOARD_RUN_ID,
        workspace_id=HORIZON_ID,
        pipeline_id=HORIZON_ONBOARD_ID,
        run_key="horizon-local-onboarding-seed",
        status="succeeded",
        started_at=first,
        completed_at=last,
        duration_ms=int((last - first).total_seconds() * 1000) if first and last and last >= first else None,
        stages=observed_stages,
        input_stats={"datasets": len(dataset_rows)},
        output_stats={"dataset_versions": len(versions)},
        quality=[],
        limitations=["This run records local seed import, not a cloud workflow."],
        provenance_kind="locally_observed",
        provenance={"notes": "Timestamps come from dataset_versions.created_at."},
        source_reference="dataset_versions",
    )
    _upsert_pipeline(
        session,
        workspace_id=HORIZON_ID,
        pipeline_id=HORIZON_SYNTH_ID,
        seed_key="horizon:pipeline:synthetic-demo",
        name="Synthetic quality demonstration workflow",
        description="Intentionally fictional run used only to demonstrate failed-run presentation. Not a real execution.",
        provider_kind="synthetic_fixture",
        category="synthetic_demonstration",
        external_reference=None,
        source_assets=[{"kind": "dataset", "name": "Quality issues (test)", "slug": "quality-issues"}],
        output_assets=[],
        topology={
            "nodes": [
                {"id": "source", "label": "Quality issues fixture", "kind": "source"},
                {"id": "validation", "label": "Contract evaluation", "kind": "validation"},
                {"id": "publish", "label": "Publish", "kind": "asset"},
            ],
            "edges": [
                {"id": "e1", "source": "source", "target": "validation", "dependency_type": "declared_pipeline"},
                {"id": "e2", "source": "validation", "target": "publish", "dependency_type": "declared_pipeline"},
            ],
            "notes": ["Synthetic demonstration. Do not treat as an operational incident."],
        },
        provenance_kind="synthetic_demonstration",
        provenance={"notes": "Fictional telemetry for the monitoring UI."},
    )
    _upsert_run(
        session,
        run_id=HORIZON_SYNTH_RUN_ID,
        workspace_id=HORIZON_ID,
        pipeline_id=HORIZON_SYNTH_ID,
        run_key="horizon-synthetic-failed-demo",
        status="failed",
        started_at=None,
        completed_at=None,
        duration_ms=None,
        stages=[
            {"node_id": "source", "label": "Quality issues fixture", "status": "succeeded", "notes": "Synthetic stage outcome."},
            {"node_id": "validation", "label": "Contract evaluation", "status": "failed", "notes": "Synthetic failure. See actual local contract results separately."},
            {"node_id": "publish", "label": "Publish", "status": "not_executed"},
        ],
        input_stats={},
        output_stats={},
        quality=[],
        limitations=[
            "This is a synthetic demonstration run. It is not an actual pipeline execution.",
            "Timestamps are unknown because the run never occurred.",
        ],
        provenance_kind="synthetic_demonstration",
        provenance={"notes": "Deterministic fixture. Not a live incident."},
        source_reference="synthetic_demonstration",
    )
    quality = session.scalar(
        select(DatasetRecord).where(DatasetRecord.workspace_id == HORIZON_ID, DatasetRecord.slug == "quality-issues")
    )
    bookings = session.scalar(
        select(DatasetRecord).where(DatasetRecord.workspace_id == HORIZON_ID, DatasetRecord.slug == "bookings")
    )
    if bookings is not None:
        existing_policy = session.scalar(
            select(FreshnessPolicyRecord).where(
                FreshnessPolicyRecord.workspace_id == HORIZON_ID,
                FreshnessPolicyRecord.dataset_id == bookings.id,
            )
        )
        if existing_policy is None:
            now = utcnow()
            session.add(
                FreshnessPolicyRecord(
                    id="a1e0c0de-0007-4000-8000-000000000121",
                    workspace_id=HORIZON_ID,
                    dataset_id=bookings.id,
                    basis="last_dataset_version",
                    expected_interval_seconds=30 * 24 * 3600,
                    warning_threshold_seconds=7 * 24 * 3600,
                    enabled=True,
                    created_at=now,
                    updated_at=now,
                )
            )
    ventas = session.scalar(
        select(DatasetRecord).where(DatasetRecord.workspace_id == RETAILSUR_ID, DatasetRecord.slug == "ventas-2026-10")
    )
    if ventas is not None:
        existing_retail = session.scalar(
            select(FreshnessPolicyRecord).where(
                FreshnessPolicyRecord.workspace_id == RETAILSUR_ID,
                FreshnessPolicyRecord.dataset_id == ventas.id,
            )
        )
        if existing_retail is None:
            now = utcnow()
            session.add(
                FreshnessPolicyRecord(
                    id="a1e0c0de-0007-4000-8000-000000000021",
                    workspace_id=RETAILSUR_ID,
                    dataset_id=ventas.id,
                    basis="last_dataset_version",
                    expected_interval_seconds=7 * 24 * 3600,
                    warning_threshold_seconds=2 * 24 * 3600,
                    enabled=True,
                    created_at=now,
                    updated_at=now,
                )
            )
    if quality is not None:
        contracts = datasets.list_contracts(HORIZON_ID, quality.id)
        if not any(item.name == "Quality issues structural baseline" for item in contracts):
            created = datasets.create_contract(
                HORIZON_ID,
                quality.id,
                ContractCreateRequest(
                    name="Quality issues structural baseline",
                    rules=[
                        ContractRuleInput(kind="required_column", column="booking_id"),
                        ContractRuleInput(kind="non_null", column="guest_id"),
                        ContractRuleInput(kind="unique", column="booking_id"),
                        ContractRuleInput(kind="numeric_range", column="amount", minimum=0, maximum=1000),
                        ContractRuleInput(kind="allowed_values", column="currency", values=["EUR"]),
                    ],
                ),
            )
            datasets.validate(HORIZON_ID, quality.id, ValidateRequest(contract_id=created.id))
            datasets.profile(HORIZON_ID, quality.id)


def _upsert_pipeline(session: Session, **kwargs) -> None:
    existing = session.scalar(
        select(PipelineDefinitionRecord).where(
            PipelineDefinitionRecord.workspace_id == kwargs["workspace_id"],
            PipelineDefinitionRecord.seed_key == kwargs["seed_key"],
        )
    )
    if existing is not None:
        return
    now = utcnow()
    session.add(
        PipelineDefinitionRecord(
            id=kwargs["pipeline_id"],
            workspace_id=kwargs["workspace_id"],
            name=kwargs["name"],
            description=kwargs["description"],
            provider_kind=kwargs["provider_kind"],
            category=kwargs["category"],
            external_reference=kwargs["external_reference"],
            source_assets_json=kwargs["source_assets"],
            output_assets_json=kwargs["output_assets"],
            topology_json=kwargs["topology"],
            provenance_kind=kwargs["provenance_kind"],
            provenance_json=kwargs["provenance"],
            status="active",
            seed_key=kwargs["seed_key"],
            created_at=now,
            updated_at=now,
        )
    )
    session.flush()


def _upsert_run(session: Session, **kwargs) -> None:
    existing = session.scalar(
        select(PipelineRunRecord).where(
            PipelineRunRecord.workspace_id == kwargs["workspace_id"],
            PipelineRunRecord.run_key == kwargs["run_key"],
        )
    )
    if existing is not None:
        return
    session.add(
        PipelineRunRecord(
            id=kwargs["run_id"],
            workspace_id=kwargs["workspace_id"],
            pipeline_id=kwargs["pipeline_id"],
            run_key=kwargs["run_key"],
            status=kwargs["status"],
            started_at=kwargs["started_at"],
            completed_at=kwargs["completed_at"],
            duration_ms=kwargs["duration_ms"],
            stages_json=kwargs["stages"],
            input_stats_json=kwargs["input_stats"],
            output_stats_json=kwargs["output_stats"],
            quality_json=kwargs["quality"],
            limitations_json=kwargs["limitations"],
            provenance_kind=kwargs["provenance_kind"],
            provenance_json=kwargs["provenance"],
            source_reference=kwargs["source_reference"],
        )
    )
    session.flush()
