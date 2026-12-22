"""Puts the live Gold table into the workspace's own semantic layer.

Everything goes into the ontology draft through the normal services. A person reviews and publishes it, and
nothing that already exists is changed, so running it twice is safe.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from app.db.models import WorkspaceConnectionRecord
from app.integrations.errors import InvalidConnectionConfig, ProviderUnavailable
from app.integrations.schemas import ConnectionPatchRequest, ConnectionWriteRequest, RegisterAssetRequest
from app.integrations.service import IntegrationService
from app.intelligence import live_gold
from app.ontology.schemas import EntityWriteRequest, MetricWriteRequest, PropertyInput

if TYPE_CHECKING:
    from app.intelligence.service import IntelligenceService

BINDING_ID = "binding.retailsur.gold"
DATASET_SLUG = "retailsur-live-gold"
ENTITY_SLUG = "daily-sales-summary"
PROPERTIES = (
    # column, name, semantic type, required
    (live_gold.ROW_KEY, "Summary row", "identifier", True),
    ("fecha", "Date", "date", True),
    ("categoria", "Category", "category", False),
    ("nombre_tienda", "Store", "category", False),
    ("id_tienda", "Store ID", "category", False),
    ("facturacion_neta", "Net revenue", "currency_amount", True),
    ("margen_bruto", "Gross margin", "currency_amount", True),
    (live_gold.COVERAGE, "Store coverage %", "percentage", False),
)
METRICS = (
    # slug, name, aggregation, measured column, description
    ("live-net-revenue", "Net revenue (Gold)", "sum", "facturacion_neta", "Recorded net revenue in the Gold daily summary. Not proof of complete coverage."),
    ("live-gross-margin", "Gross margin (Gold)", "sum", "margen_bruto", "Recorded gross margin in the Gold daily summary."),
    (
        "live-summary-rows",
        "Daily summary rows (Gold)",
        "count",
        None,
        "Number of day, store and category combinations with recorded sales. These are not transactions or tickets.",
    ),
)


def semantic_state(service: IntelligenceService, workspace_id: str) -> str:
    """not_connected, draft (waiting for someone to publish it) or published."""
    published = {item.get("slug") for item in service.ontology.context(workspace_id).entities}
    if ENTITY_SLUG in published:
        return "published"
    drafted = {item.slug for item in service.ontology.list_entities(workspace_id)}
    return "draft" if ENTITY_SLUG in drafted else "not_connected"


def connect(service: IntelligenceService, workspace_id: str, *, agent_access: bool) -> dict[str, Any]:
    session, ontology, datasets = service.session, service.ontology, service.datasets
    integrations = IntegrationService(session, service.workspaces, datasets, service.settings)
    connection_id = session.scalar(
        select(WorkspaceConnectionRecord.id).where(
            WorkspaceConnectionRecord.workspace_id == workspace_id, WorkspaceConnectionRecord.binding_id == BINDING_ID
        )
    )
    if connection_id is None:
        connection_id = integrations.create_connection(
            workspace_id,
            ConnectionWriteRequest(name="RetailSur live Gold", binding_id=BINDING_ID, agent_access=agent_access, max_duration_ms=30_000),
        ).id
    else:
        integrations.patch_connection(workspace_id, connection_id, ConnectionPatchRequest(agent_access=agent_access))
    verified = integrations.verify_connection(workspace_id, connection_id)
    if verified.status != "operational":
        raise ProviderUnavailable((verified.last_failure or {}).get("notes") or "The Gold table could not be verified.")

    row = datasets.repo.get_dataset_by_slug(workspace_id, DATASET_SLUG)
    if row is None:
        registered = integrations.register_asset(
            workspace_id,
            connection_id,
            RegisterAssetRequest(
                asset_id=live_gold.TABLE, name="RetailSur Gold daily sales", slug=DATASET_SLUG, data_policy_acknowledged=True
            ),
        )
        dataset_id = registered.id
    else:
        dataset_id = row.id
    columns = {item.name: item.id for item in datasets.schema(workspace_id, dataset_id).columns}
    if live_gold.ROW_KEY not in columns:
        raise InvalidConnectionConfig("The Gold table lacks the documented day, store and category columns.")

    entity = next((item for item in ontology.list_entities(workspace_id) if item.slug == ENTITY_SLUG), None)
    if entity is None:
        entity = ontology.create_entity(
            workspace_id,
            EntityWriteRequest(
                name="Daily sales summary",
                slug=ENTITY_SLUG,
                plural_name="Daily sales summaries",
                description="Gold totals for one day, store and category. Aggregates only: no customers, products or tickets.",
                icon="layers",
                dataset_id=dataset_id,
                identity_property_slug=live_gold.ROW_KEY.replace("_", "-"),
                identity_confirmed=True,
                properties=[
                    PropertyInput(
                        name=name,
                        slug=column.replace("_", "-"),
                        semantic_type=semantic,  # type: ignore[arg-type]
                        required=required,
                        is_identifier=column == live_gold.ROW_KEY,
                        display_order=index,
                        column_id=columns[column],
                    )
                    for index, (column, name, semantic, required) in enumerate(PROPERTIES)
                    if column in columns
                ],
            ),
        )
    properties = {item.slug: item.id for item in ontology.get_entity(workspace_id, entity.id).properties}
    existing = {item.slug for item in ontology.list_metrics(workspace_id)}
    created = []
    for slug, name, aggregation, column, description in METRICS:
        if slug in existing:
            continue
        ontology.create_metric(
            workspace_id,
            MetricWriteRequest(
                name=name,
                slug=slug,
                description=description,
                entity_type_id=entity.id,
                aggregation=aggregation,  # type: ignore[arg-type]
                measure_property_id=properties[column.replace("_", "-")] if column else None,
                unit="EUR" if column else None,
            ),
        )
        created.append(slug)
    return {
        "semantic_state": semantic_state(service, workspace_id),
        "connection_id": connection_id,
        "dataset_id": dataset_id,
        "entity_type_id": entity.id,
        "created_metrics": created,
    }
