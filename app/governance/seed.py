from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.datasets.service import DatasetService
from app.db.models import ActionProposalRecord, PipelineDefinitionRecord, WorkspaceRecord, utcnow
from app.entities.service import EntityService
from app.governance.schemas import OriginClaim, ProposalCreateRequest, ProposalDecisionRequest
from app.governance.service import GovernanceService
from app.intelligence.service import IntelligenceService
from app.investigations.seed import HORIZON_SEED
from app.investigations.service import InvestigationService
from app.modules.registry import validate_enabled_modules
from app.ontology.service import OntologyService
from app.operations.service import OperationsService
from app.security.local_identity import LocalIdentity
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID
from app.workspaces.schemas import WorkspaceConfiguration
from app.workspaces.service import WorkspaceService

GOVERNANCE_MODULE_FLAG = "sprint10_governance_modules"
HORIZON_PENDING_SEED = "horizon:proposal:follow-up-pending"
HORIZON_REJECTED_SEED = "horizon:proposal:follow-up-rejected"
RETAIL_BLOCKED_SEED = "retailsur:proposal:pipeline-rerun-blocked"


def seed_governance(session: Session, identity: LocalIdentity, settings: Settings) -> None:
    _enable_governance_modules(session, HORIZON_ID)
    _enable_governance_modules(session, RETAILSUR_ID)
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    ontology = OntologyService(session, workspaces, datasets)
    intelligence = IntelligenceService(session, ontology, settings)
    entities = EntityService(session, ontology, intelligence, settings)
    operations = OperationsService(session, workspaces, datasets)
    investigations = InvestigationService(session, workspaces, intelligence, entities, datasets, operations, settings)
    governance = GovernanceService(session, workspaces, investigations)

    horizon = session.get(WorkspaceRecord, HORIZON_ID)
    retail = session.get(WorkspaceRecord, RETAILSUR_ID)
    if horizon is None or retail is None:
        return

    investigation = investigations.get_by_seed(HORIZON_ID, HORIZON_SEED)
    if investigation is not None:
        _seed_follow_up_pending(governance, HORIZON_ID, investigation.id)
        _seed_follow_up_rejected(governance, HORIZON_ID, investigation.id)

    pipeline = session.scalar(
        select(PipelineDefinitionRecord).where(
            PipelineDefinitionRecord.workspace_id == RETAILSUR_ID,
            PipelineDefinitionRecord.provider_kind == "azure_data_factory",
        )
    )
    if pipeline is not None:
        _seed_blocked_pipeline(governance, RETAILSUR_ID, pipeline.id)


def _enable_governance_modules(session: Session, workspace_id: str) -> None:
    row = session.get(WorkspaceRecord, workspace_id)
    if row is None:
        return
    configuration = WorkspaceConfiguration.model_validate(row.configuration_json)
    if configuration.metadata.get(GOVERNANCE_MODULE_FLAG) == "1":
        return
    modules = list(configuration.enabled_modules)
    for module_id in ("automations", "approvals"):
        if module_id not in modules:
            modules.append(module_id)
    configuration.enabled_modules = validate_enabled_modules(modules)
    configuration.metadata[GOVERNANCE_MODULE_FLAG] = "1"
    row.configuration_json = configuration.model_dump()
    row.updated_at = utcnow()


def _exists(session: Session, workspace_id: str, seed_key: str) -> bool:
    return (
        session.scalar(
            select(ActionProposalRecord).where(
                ActionProposalRecord.workspace_id == workspace_id,
                ActionProposalRecord.seed_key == seed_key,
            )
        )
        is not None
    )


def _seed_follow_up_pending(governance: GovernanceService, workspace_id: str, investigation_id: str) -> None:
    if _exists(governance.session, workspace_id, HORIZON_PENDING_SEED):
        return
    created = governance.create_proposal(
        workspace_id,
        ProposalCreateRequest(
            action_id="investigation.follow_up",
            payload={
                "investigation_id": investigation_id,
                "description": "Review synthetic contract failures with the property operations lead.",
            },
            justification="Seeded Horizon journey: follow-up stays in the approval queue until a reviewer decides.",
            origin=OriginClaim(kind="investigation", investigation_id=investigation_id),
        ),
        seed_key=HORIZON_PENDING_SEED,
        demonstration=True,
    )
    governance.validate(workspace_id, created.id)
    governance.submit(workspace_id, created.id)


def _seed_follow_up_rejected(governance: GovernanceService, workspace_id: str, investigation_id: str) -> None:
    if _exists(governance.session, workspace_id, HORIZON_REJECTED_SEED):
        return
    created = governance.create_proposal(
        workspace_id,
        ProposalCreateRequest(
            action_id="investigation.follow_up",
            payload={
                "investigation_id": investigation_id,
                "description": "Escalate a synthetic defect as if it were a live incident.",
            },
            justification="Seeded rejected proposal showing that demonstration data is not an operational incident.",
            origin=OriginClaim(kind="investigation", investigation_id=investigation_id),
        ),
        seed_key=HORIZON_REJECTED_SEED,
        demonstration=True,
    )
    validated = governance.validate(workspace_id, created.id)
    submitted = governance.submit(workspace_id, created.id)
    governance.reject(
        workspace_id,
        submitted.id,
        ProposalDecisionRequest(
            rationale="Synthetic demonstration data is labelled. Do not treat it as a live incident.",
            revision=validated.revision,
            payload_hash=validated.payload_hash,
        ),
    )


def _seed_blocked_pipeline(governance: GovernanceService, workspace_id: str, pipeline_id: str) -> None:
    if _exists(governance.session, workspace_id, RETAIL_BLOCKED_SEED):
        return
    governance.create_proposal(
        workspace_id,
        ProposalCreateRequest(
            action_id="pipeline.rerun_request",
            payload={
                "pipeline_id": pipeline_id,
                "reason": "Request a documented historical pipeline rerun without Azure connectivity.",
            },
            justification="RetailSur has historical ADF evidence and no live Data Factory connection.",
            origin=OriginClaim(kind="user", pipeline_id=pipeline_id),
        ),
        seed_key=RETAIL_BLOCKED_SEED,
        demonstration=False,
    )
