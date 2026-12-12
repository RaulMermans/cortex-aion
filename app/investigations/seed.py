"""Idempotent demonstration investigations. Does not overwrite user-authored records."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.datasets.service import DatasetService
from app.db.models import DatasetRecord, OperationalObservationRecord, PipelineRunRecord
from app.entities.service import EntityService
from app.intelligence.service import IntelligenceService
from app.investigations.schemas import (
    DecisionWriteRequest,
    EvidenceAttachRequest,
    FindingWriteRequest,
    FollowUpWriteRequest,
    HypothesisWriteRequest,
    InvestigationCreateRequest,
    InvestigationPatchRequest,
)
from app.investigations.service import InvestigationService
from app.ontology.service import OntologyService
from app.operations.evidence import (
    CONTENT_COMPARISON_PASS,
    CONTENT_COMPARISON_TOTAL,
    CORE_QUALITY_ASSERTIONS_PASS,
    CORE_QUALITY_ASSERTIONS_TOTAL,
    EXACT_DUPLICATE_LINES,
    INTERPRETATION,
    ORIGINAL_TRANSACTION_LINES,
    QUARANTINED_LINES,
    README_SOURCE,
    RECONCILIATION_IDENTITY,
    SILVER_TRANSACTION_LINES,
    STORES_TOTAL,
    STORES_WITH_SOURCE_31_OCT,
)
from app.operations.service import OperationsService
from app.security.local_identity import LocalIdentity
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID
from app.workspaces.service import WorkspaceService

RETAIL_SEED = "retailsur:inv:coverage-2026-10"
HORIZON_SEED = "horizon:inv:quality-contract"


def seed_investigations(session: Session, identity: LocalIdentity, settings: Settings) -> None:
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    entities = EntityService(session, ontology, intelligence, settings)
    operations = OperationsService(session, workspaces, datasets)
    service = InvestigationService(session, workspaces, intelligence, entities, datasets, operations, settings)
    _seed_retailsur(session, service)
    _seed_horizon(session, service, datasets)


def _seed_retailsur(session: Session, service: InvestigationService) -> None:
    if service.workspaces.repo.get_optional(RETAILSUR_ID) is None:
        return
    if service.get_by_seed(RETAILSUR_ID, RETAIL_SEED) is not None:
        return
    created = service.create(
        RETAILSUR_ID,
        InvestigationCreateRequest(
            title="Incomplete store coverage — October 31, 2026",
            description=(
                "Demonstration investigation using documented RetailSur historical lakehouse evidence. "
                "It is not a decision taken by RetailSur operators."
            ),
            business_question="Can the available October financial aggregates be treated as complete business performance?",
            category="data_availability",
            priority="high",
        ),
        seed_key=RETAIL_SEED,
        demonstration=True,
    )
    keys = [
        "retailsur:obs:original-lines",
        "retailsur:obs:duplicates",
        "retailsur:obs:silver-lines",
        "retailsur:obs:quarantine",
        "retailsur:obs:quality-assertions",
        "retailsur:obs:content-comparison",
        "retailsur:obs:coverage-31-oct",
        "retailsur:obs:identity",
    ]
    evidence_ids = []
    for key in keys:
        observation = session.scalar(
            select(OperationalObservationRecord).where(
                OperationalObservationRecord.workspace_id == RETAILSUR_ID,
                OperationalObservationRecord.seed_key == key,
            )
        )
        if observation is None:
            continue
        attached = service.attach_evidence(
            RETAILSUR_ID,
            created.id,
            EvidenceAttachRequest(kind="operational_observation", observation_id=observation.id),
        )
        evidence_ids.append(attached.id)
    run = session.scalar(
        select(PipelineRunRecord).where(
            PipelineRunRecord.workspace_id == RETAILSUR_ID,
            PipelineRunRecord.run_key == "retailsur-historical-2026-10",
        )
    )
    if run is not None:
        attached = service.attach_evidence(
            RETAILSUR_ID,
            created.id,
            EvidenceAttachRequest(kind="pipeline_run", run_id=run.id),
        )
        evidence_ids.append(attached.id)
    coverage = [item for item in evidence_ids[:]]
    for statement in (
        "Incomplete source export omitted ten stores on 31 October.",
        "Delayed ingestion has not yet landed the missing store-level extracts.",
        "Missing store-level records exist in source systems but were not present in the documented snapshot.",
    ):
        service.add_hypothesis(
            RETAILSUR_ID,
            created.id,
            HypothesisWriteRequest(
                statement=statement,
                status="proposed",
                supporting_evidence_ids=coverage[-2:] if coverage else [],
                assessment_notes="Demonstration hypothesis. No cause has been established.",
            ),
            demonstration=True,
        )
    service.add_finding(
        RETAILSUR_ID,
        created.id,
        FindingWriteRequest(
            statement=(
                f"Documented historical records establish store coverage of "
                f"{STORES_WITH_SOURCE_31_OCT} of {STORES_TOTAL} stores on 31 October 2026 "
                f"({STORES_WITH_SOURCE_31_OCT / STORES_TOTAL:.0%}). "
                f"Transaction-line reconciliation is {RECONCILIATION_IDENTITY} "
                f"({ORIGINAL_TRANSACTION_LINES:,} original; {EXACT_DUPLICATE_LINES:,} duplicates; "
                f"{SILVER_TRANSACTION_LINES:,} Silver; {QUARANTINED_LINES:,} quarantined). "
                f"Quality assertions {CORE_QUALITY_ASSERTIONS_PASS}/{CORE_QUALITY_ASSERTIONS_TOTAL} PASS; "
                f"content comparisons {CONTENT_COMPARISON_PASS}/{CONTENT_COMPARISON_TOTAL} PASS. "
                "These records do not establish zero sales, stockouts, pipeline failure, "
                "commercial underperformance, or the cause of missing records."
            ),
            evidence_ids=evidence_ids,
            limitations=INTERPRETATION + f" Sources: {README_SOURCE} and the historical Databricks notebook.",
            assessment="observed_fact",
        ),
        demonstration=True,
    )
    decision = service.add_decision(
        RETAILSUR_ID,
        created.id,
        DecisionWriteRequest(
            statement="Reconcile the missing store-level extracts before treating the financial aggregates as complete.",
            rationale=(
                "Coverage is 75% of stores on 31 October in the documented snapshot. "
                "Financial completeness cannot be assumed until the missing extracts are reconciled."
            ),
            alternatives="Treat the October Gold aggregates as complete despite missing store coverage.",
            uncertainty="The cause of missing coverage is not established. This is a proposed demonstration decision, not an actual RetailSur decision.",
            evidence_ids=evidence_ids,
            status="proposed",
        ),
        demonstration=True,
    )
    for description in (
        "Obtain missing store extracts for 31 October 2026.",
        "Compare expected and observed source coverage.",
        "Re-evaluate completeness after reconciliation.",
    ):
        service.add_follow_up(
            RETAILSUR_ID,
            created.id,
            FollowUpWriteRequest(description=description, decision_id=decision.id),
            demonstration=True,
        )
    service.patch(
        RETAILSUR_ID,
        created.id,
        InvestigationPatchRequest(
            outcome_statement=(
                "The investigation documents incomplete store coverage for 31 October 2026. "
                "Financial aggregates remain provisional pending reconciliation."
            ),
            limitations=INTERPRETATION,
        ),
    )


def _seed_horizon(session: Session, service: InvestigationService, datasets: DatasetService) -> None:
    if service.workspaces.repo.get_optional(HORIZON_ID) is None:
        return
    if service.get_by_seed(HORIZON_ID, HORIZON_SEED) is not None:
        return
    quality = session.scalar(
        select(DatasetRecord).where(DatasetRecord.workspace_id == HORIZON_ID, DatasetRecord.slug == "quality-issues")
    )
    if quality is None:
        return
    created = service.create(
        HORIZON_ID,
        InvestigationCreateRequest(
            title="Investigate structural data contract violations",
            description=(
                "Demonstration investigation created from actual local validation of the synthetic "
                "Quality Issues dataset. Not an Azure pipeline incident."
            ),
            business_question="Can the Quality Issues dataset be used in business intelligence given its structural contract results?",
            category="data_quality",
            priority="medium",
        ),
        seed_key=HORIZON_SEED,
        demonstration=True,
    )
    evidence_ids = []
    if quality.current_version_id:
        attached = service.attach_evidence(
            HORIZON_ID,
            created.id,
            EvidenceAttachRequest(kind="dataset_version", dataset_id=quality.id, version_id=quality.current_version_id),
        )
        evidence_ids.append(attached.id)
    contracts = datasets.list_contracts(HORIZON_ID, quality.id)
    contract = next((item for item in contracts if item.name == "Quality issues structural baseline"), None)
    if contract is not None:
        attached = service.attach_evidence(
            HORIZON_ID,
            created.id,
            EvidenceAttachRequest(kind="contract_result", dataset_id=quality.id, contract_id=contract.id),
        )
        evidence_ids.append(attached.id)
    alerts = service.operations.alerts(HORIZON_ID)
    alert = next((item for item in alerts if item.category == "contract_failed" and item.resource_id == quality.id), None)
    if alert is not None:
        attached = service.attach_evidence(
            HORIZON_ID,
            created.id,
            EvidenceAttachRequest(kind="operational_alert", alert_id=alert.id),
        )
        evidence_ids.append(attached.id)
    service.add_hypothesis(
        HORIZON_ID,
        created.id,
        HypothesisWriteRequest(
            statement="Invalid source records were generated as part of the synthetic Quality Issues fixture.",
            status="under_evaluation",
            supporting_evidence_ids=evidence_ids,
            assessment_notes="Demonstration hypothesis. The dataset is synthetic; this is not a live operational incident.",
        ),
        demonstration=True,
    )
    service.add_finding(
        HORIZON_ID,
        created.id,
        FindingWriteRequest(
            statement=(
                "Local evaluation of the Quality Issues structural contract reports failing rules. "
                "Those rows remain in the fixture and are not quarantined records. "
                "This is locally observed validation of synthetic data, not a synthetic pipeline-failure fixture."
            ),
            evidence_ids=evidence_ids,
            limitations=(
                "All Horizon business data is synthetic. A failed structural rule does not by itself establish "
                "fraud, operational failure or commercial impact. Do not confuse this with the labelled synthetic failed run."
            ),
            assessment="observed_fact",
        ),
        demonstration=True,
    )
    decision = service.add_decision(
        HORIZON_ID,
        created.id,
        DecisionWriteRequest(
            statement=(
                "Review the invalid source records and applicable business rules before using the affected dataset in business intelligence."
            ),
            rationale="Structural contract evaluation failed on the current dataset version.",
            alternatives="Ignore the contract failures and use the dataset in intelligence anyway.",
            uncertainty="This is a proposed demonstration decision. Records are not automatically repaired.",
            evidence_ids=evidence_ids,
            status="proposed",
        ),
        demonstration=True,
    )
    service.add_follow_up(
        HORIZON_ID,
        created.id,
        FollowUpWriteRequest(
            description="Inspect failing contract rules in Data Hub and decide whether the fixture should be excluded from intelligence.",
            decision_id=decision.id,
        ),
        demonstration=True,
    )
    service.patch(
        HORIZON_ID,
        created.id,
        InvestigationPatchRequest(
            outcome_statement="Structural contract violations are documented from local evaluation of synthetic data.",
            limitations="Synthetic data. Locally observed validation is not a live Azure quality incident.",
        ),
    )
