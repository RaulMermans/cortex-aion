"""Idempotent ontology seed using the same service as user authoring."""
from __future__ import annotations

from json import dumps

from sqlalchemy.orm import Session

from app.config import Settings
from app.datasets.service import DatasetService
from app.db.models import OntologyRevisionRecord
from app.ontology.repository import OntologyRepository
from app.ontology.schemas import (
    EntityWriteRequest,
    MetricFilterInput,
    MetricWriteRequest,
    PropertyInput,
    PublishRequest,
    RelationshipWriteRequest,
)
from app.ontology.service import OntologyService
from app.security.local_identity import LocalIdentity
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID
from app.workspaces.service import WorkspaceService


def seed_ontologies(session: Session, identity: LocalIdentity, settings: Settings) -> None:
    workspaces = WorkspaceService(session, identity)
    datasets = DatasetService(session, workspaces, settings)
    service = OntologyService(session, workspaces, datasets)
    _seed_horizon(session, service, datasets)
    _seed_retailsur(session, service, datasets)
    _repair_retailsur_placeholder_metrics(session, service)


def _seed_horizon(session: Session, service: OntologyService, datasets: DatasetService) -> None:
    workspace_id = HORIZON_ID
    if service.workspaces.repo.get_optional(workspace_id) is None:
        return
    ontology = service._ensure_ontology(workspace_id, "Horizon Hospitality")
    if ontology.seed_key == "horizon:ontology":
        _extend_untouched_horizon(session, service, datasets, ontology)
        return
    if OntologyRepository(session).list_entities(ontology.id, include_archived=True):
        return
    guests = _dataset(datasets, workspace_id, "guests")
    properties = _dataset(datasets, workspace_id, "properties")
    bookings = _dataset(datasets, workspace_id, "bookings")
    services = _dataset(datasets, workspace_id, "services")
    transactions = _dataset(datasets, workspace_id, "service-transactions")

    guest = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Guest",
            slug="guest",
            plural_name="Guests",
            description="Registered guest identity in the synthetic Horizon workspace.",
            icon="users",
            dataset_id=guests.id,
            identity_property_slug="guest-id",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                guests.id,
                [
                    ("guest_id", "Guest ID", "identifier", True, True),
                    ("guest_segment", "Guest segment", "category", True, False),
                    ("country", "Country", "category", False, False),
                    ("registration_date", "Registration date", "date", False, False),
                ],
            ),
        ),
    )
    prop = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Property",
            slug="property",
            plural_name="Properties",
            description="Hotel property operated by the fictional Horizon group.",
            icon="hotel",
            dataset_id=properties.id,
            identity_property_slug="property-id",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                properties.id,
                [
                    ("property_id", "Property ID", "identifier", True, True),
                    ("property_name", "Property name", "text", True, False),
                    ("city", "City", "category", False, False),
                    ("property_category", "Property category", "category", False, False),
                ],
            ),
        ),
    )
    booking = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Booking",
            slug="booking",
            plural_name="Bookings",
            description="Stay booking linking a guest to a property. net_revenue is a synthetic booking value, not recognized accounting revenue.",
            icon="briefcase",
            dataset_id=bookings.id,
            identity_property_slug="booking-id",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                bookings.id,
                [
                    ("booking_id", "Booking ID", "identifier", True, True),
                    ("guest_id", "Guest ID", "identifier", True, False),
                    ("property_id", "Property ID", "identifier", True, False),
                    ("booking_date", "Booking date", "date", False, False),
                    ("check_in", "Check-in", "date", False, False),
                    ("check_out", "Check-out", "date", False, False),
                    ("booking_status", "Booking status", "category", True, False),
                    ("net_revenue", "Net booking value", "currency_amount", False, False),
                    ("currency", "Currency", "currency_code", True, False),
                ],
            ),
        ),
    )
    service_ent = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Service",
            slug="service",
            plural_name="Services",
            description="Ancillary service catalog.",
            icon="spark",
            dataset_id=services.id,
            identity_property_slug="service-id",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                services.id,
                [
                    ("service_id", "Service ID", "identifier", True, True),
                    ("service_name", "Service name", "text", True, False),
                    ("service_category", "Service category", "category", False, False),
                ],
            ),
        ),
    )
    txn = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Service transaction",
            slug="service-transaction",
            plural_name="Service transactions",
            description="Ancillary service purchase attached to a booking. Synthetic EUR amounts.",
            icon="shopping-bag",
            dataset_id=transactions.id,
            identity_property_slug="transaction-id",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                transactions.id,
                [
                    ("transaction_id", "Transaction ID", "identifier", True, True),
                    ("booking_id", "Booking ID", "identifier", True, False),
                    ("service_id", "Service ID", "identifier", True, False),
                    ("transaction_date", "Transaction date", "date", False, False),
                    ("amount", "Amount", "currency_amount", True, False),
                    ("currency", "Currency", "currency_code", True, False),
                ],
            ),
        ),
    )
    guest_id = _prop(guest, "guest-id").id
    booking_guest = _prop(booking, "guest-id").id
    property_id = _prop(prop, "property-id").id
    booking_property = _prop(booking, "property-id").id
    booking_id = _prop(booking, "booking-id").id
    txn_booking = _prop(txn, "booking-id").id
    service_id = _prop(service_ent, "service-id").id
    txn_service = _prop(txn, "service-id").id
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="makes",
            inverse_name="made by",
            cardinality="one_to_many",
            source_entity_type_id=guest.id,
            target_entity_type_id=booking.id,
            source_property_id=guest_id,
            target_property_id=booking_guest,
            description="A guest may have many bookings.",
        ),
    )
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="hosts",
            inverse_name="hosted at",
            cardinality="one_to_many",
            source_entity_type_id=prop.id,
            target_entity_type_id=booking.id,
            source_property_id=property_id,
            target_property_id=booking_property,
            description="A property may have many bookings.",
        ),
    )
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="includes",
            inverse_name="attached to",
            cardinality="one_to_many",
            source_entity_type_id=booking.id,
            target_entity_type_id=txn.id,
            source_property_id=booking_id,
            target_property_id=txn_booking,
            description="A booking may include ancillary service transactions.",
        ),
    )
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="sold as",
            inverse_name="is a",
            cardinality="one_to_many",
            source_entity_type_id=service_ent.id,
            target_entity_type_id=txn.id,
            source_property_id=service_id,
            target_property_id=txn_service,
            description="A catalog service may appear on many transactions.",
        ),
    )
    status_id = _prop(booking, "booking-status").id
    revenue_id = _prop(booking, "net-revenue").id
    currency_id = _prop(booking, "currency").id
    guest_on_booking = _prop(booking, "guest-id").id
    txn_amount = _prop(txn, "amount").id
    txn_currency = _prop(txn, "currency").id
    cancelled = MetricFilterInput(property_id=status_id, operator="neq", value="cancelled")
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Total booking records",
            slug="total-booking-records",
            description="Count of synthetic booking records. Includes cancelled stays.",
            entity_type_id=booking.id,
            aggregation="count",
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Unique guests with bookings",
            slug="unique-guests-with-bookings",
            description="Distinct guest identifiers present on booking records.",
            entity_type_id=booking.id,
            aggregation="count_distinct",
            measure_property_id=guest_on_booking,
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Net booking value (non-cancelled)",
            slug="net-booking-value-non-cancelled",
            description=(
                "Sum of synthetic net_revenue for bookings whose status is not cancelled. "
                "EUR fixture amounts only. Not recognized accounting revenue."
            ),
            entity_type_id=booking.id,
            aggregation="sum",
            measure_property_id=revenue_id,
            filters=[cancelled],
            unit="EUR",
            currency_property_id=currency_id,
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Average net booking value (non-cancelled)",
            slug="average-net-booking-value-non-cancelled",
            description="Average synthetic net_revenue excluding cancelled bookings. EUR. Not a live hospitality KPI.",
            entity_type_id=booking.id,
            aggregation="average",
            measure_property_id=revenue_id,
            filters=[cancelled],
            unit="EUR",
            currency_property_id=currency_id,
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Ancillary service transaction amount",
            slug="ancillary-service-transaction-amount",
            description="Sum of synthetic ancillary service transaction amounts in EUR.",
            entity_type_id=txn.id,
            aggregation="sum",
            measure_property_id=txn_amount,
            unit="EUR",
            currency_property_id=txn_currency,
        ),
    )
    _create_daily_operations(service, datasets, prop)
    service.validate(workspace_id)
    service.publish(workspace_id, PublishRequest(notes="Seeded Horizon Hospitality demonstration ontology. Quality-issues fixture excluded."))
    ontology.seed_key = "horizon:ontology"
    session.flush()


def _create_daily_operations(service: OntologyService, datasets: DatasetService, hotel) -> None:
    dataset = _dataset(datasets, HORIZON_ID, "daily-operations")
    entity = service.create_entity(
        HORIZON_ID,
        EntityWriteRequest(
            name="Operating day",
            slug="operating-day",
            plural_name="Operating days",
            description="One property on one day. Synthetic rooms and room revenue, not real hotel results.",
            icon="hotel",
            dataset_id=dataset.id,
            identity_property_slug="operating-day-id",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                HORIZON_ID,
                dataset.id,
                [
                    ("operating_day_id", "Operating day ID", "identifier", True, True),
                    ("stay_date", "Stay date", "date", True, False),
                    ("property_name", "Property", "category", True, False),
                    ("city", "City", "category", False, False),
                    ("property_category", "Property category", "category", False, False),
                    ("property_id", "Property ID", "identifier", True, False),
                    ("rooms_available", "Rooms available", "integer", False, False),
                    ("rooms_sold", "Rooms sold", "integer", False, False),
                    ("occupancy_pct", "Occupancy", "percentage", False, False),
                    ("room_revenue", "Room revenue", "currency_amount", False, False),
                    ("currency", "Currency", "currency_code", True, False),
                ],
            ),
        ),
    )
    service.create_relationship(
        HORIZON_ID,
        RelationshipWriteRequest(
            name="operates",
            inverse_name="operated at",
            cardinality="one_to_many",
            source_entity_type_id=hotel.id,
            target_entity_type_id=entity.id,
            source_property_id=_prop(hotel, "property-id").id,
            target_property_id=_prop(entity, "property-id").id,
            description="A property has one operating record per day.",
        ),
    )
    for name, slug, description, aggregation, measure, unit, currency in (
        ("Room revenue", "room-revenue", "Sum of synthetic room revenue in EUR. Not recognized accounting revenue.", "sum", "room-revenue", "EUR", True),
        ("Rooms sold", "rooms-sold", "Synthetic room nights sold.", "sum", "rooms-sold", "rooms", False),
        ("Average occupancy", "average-occupancy", "Average of each property's daily occupancy. Every property counts the same, whatever its size.", "average", "occupancy-pct", "%", False),
    ):
        service.create_metric(
            HORIZON_ID,
            MetricWriteRequest(
                name=name,
                slug=slug,
                description=description,
                entity_type_id=entity.id,
                aggregation=aggregation,
                measure_property_id=_prop(entity, measure).id,
                unit=unit,
                currency_property_id=_prop(entity, "currency").id if currency else None,
            ),
        )


def _extend_untouched_horizon(session: Session, service: OntologyService, datasets: DatasetService, ontology) -> None:
    """Gives an existing demonstration workspace the daily operations model, only if nobody has edited its ontology."""
    revision = session.get(OntologyRevisionRecord, ontology.current_revision_id or "")
    workspace = service.workspaces.get(HORIZON_ID)
    published_slugs = {item.get("slug") for item in ((revision.snapshot_json or {}).get("entities") or [])} if revision else set()
    if ontology.current_revision != 1 or "operating-day" in published_slugs or not published_slugs:
        return
    if workspace.status != "active" or workspace.role not in {"owner", "editor"}:
        return
    if datasets.repo.get_dataset_by_seed(HORIZON_ID, "horizon:daily-operations") is None:
        return
    published = revision.snapshot_json or {}
    draft = service._snapshot(ontology, service.validate(HORIZON_ID))
    if any(_comparable(draft.get(key)) != _comparable(published.get(key)) for key in ("entities", "relationships", "metrics")):
        return
    hotel = next((item for item in service.get_document(HORIZON_ID).entities if item.slug == "property"), None)
    if hotel is None:
        return
    _create_daily_operations(service, datasets, hotel)
    service.validate(HORIZON_ID)
    service.publish(HORIZON_ID, PublishRequest(notes="Added the synthetic daily operations model (Sprint 12C)."))
    session.flush()


def _comparable(items) -> str:
    return dumps(sorted((dumps(item, sort_keys=True, default=str) for item in items or [])))


def _seed_retailsur(session: Session, service: OntologyService, datasets: DatasetService) -> None:
    workspace_id = RETAILSUR_ID
    if service.workspaces.repo.get_optional(workspace_id) is None:
        return
    ontology = service._ensure_ontology(workspace_id, "RetailSur")
    if ontology.seed_key == "retailsur:ontology":
        return
    if OntologyRepository(session).list_entities(ontology.id, include_archived=True):
        return
    erp = _dataset(datasets, workspace_id, "clientes-erp")
    productos = _dataset(datasets, workspace_id, "productos")
    tiendas = _dataset(datasets, workspace_id, "tiendas")
    ventas = _dataset(datasets, workspace_id, "ventas-2026-10")
    crm = _dataset(datasets, workspace_id, "clientes-crm")

    customer = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Customer",
            slug="customer",
            plural_name="Customers",
            description=(
                "Draft customer object mapped to the documented ERP customer extract. "
                "CRM identity (clientes-crm) and correspondence are registered separately in Data Hub. "
                "Azure is not connected; identity consolidation remains a lakehouse concern."
            ),
            icon="users",
            dataset_id=erp.id,
            identity_property_slug="id-cliente-erp",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                erp.id,
                [("id_cliente_erp", "ERP customer ID", "identifier", True, True)],
            ),
        ),
    )
    service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="CRM customer identity",
            slug="crm-customer-identity",
            plural_name="CRM customer identities",
            description=(
                "Draft CRM identity from documented clientes_crm.csv. Additional CRM attributes were not verified "
                "from notebook source alone and are not fabricated. Correspondence to ERP is not auto-resolved."
            ),
            icon="users",
            dataset_id=crm.id,
            identity_property_slug="id-cliente-crm",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                crm.id,
                [
                    ("id_cliente_crm", "CRM customer ID", "identifier", True, True),
                    ("email", "Email (documented, not previewed)", "text", False, False),
                ],
            ),
        ),
    )
    product = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Product",
            slug="product",
            plural_name="Products",
            description="Draft product object from documented productos.json metadata. Types such as coste are unverified.",
            icon="shopping-bag",
            dataset_id=productos.id,
            identity_property_slug="id-producto",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                productos.id,
                [
                    ("id_producto", "Product ID", "identifier", True, True),
                    ("nombre", "Name", "text", False, False),
                    ("categoria", "Category", "category", False, False),
                    ("coste", "Cost (native type unverified)", "text", False, False),
                    ("precio_venta", "Sale price (native type unverified)", "text", False, False),
                ],
            ),
        ),
    )
    store = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Store",
            slug="store",
            plural_name="Stores",
            description="Draft store object from documented tiendas.csv metadata.",
            icon="store",
            dataset_id=tiendas.id,
            identity_property_slug="id-tienda",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                tiendas.id,
                [
                    ("id_tienda", "Store ID", "identifier", True, True),
                    ("nombre", "Name", "text", False, False),
                    ("provincia", "Province", "category", False, False),
                    ("m2", "Floor area (native type unverified)", "text", False, False),
                ],
            ),
        ),
    )
    transaction = service.create_entity(
        workspace_id,
        EntityWriteRequest(
            name="Transaction",
            slug="transaction",
            plural_name="Transactions",
            description=(
                "Draft ticket-line object from documented ventas_2026_10.csv. Semicolon-delimited CSV is documented, "
                "not connected. No live row counts or financial results are claimed."
            ),
            icon="briefcase",
            dataset_id=ventas.id,
            identity_property_slug="id-tique",
            identity_confirmed=True,
            properties=_props_from_schema(
                datasets,
                workspace_id,
                ventas.id,
                [
                    ("id_tique", "Ticket ID", "identifier", True, True),
                    ("tipo", "Line type", "category", False, False),
                    ("unidades", "Units (pre-normalization)", "text", False, False),
                    ("precio_unitario", "Unit price (documented decimal comma)", "text", False, False),
                    ("id_producto", "Product ID", "identifier", True, False),
                    ("id_tienda", "Store ID", "identifier", True, False),
                    ("id_cliente_erp", "ERP customer ID", "identifier", False, False),
                ],
            ),
        ),
    )
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="purchases",
            inverse_name="purchased by",
            cardinality="one_to_many",
            source_entity_type_id=customer.id,
            target_entity_type_id=transaction.id,
            source_property_id=_prop(customer, "id-cliente-erp").id,
            target_property_id=_prop(transaction, "id-cliente-erp").id,
            description="Draft link using documented ERP customer identifiers. Not record-validated.",
        ),
    )
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="sold as",
            inverse_name="contains",
            cardinality="one_to_many",
            source_entity_type_id=product.id,
            target_entity_type_id=transaction.id,
            source_property_id=_prop(product, "id-producto").id,
            target_property_id=_prop(transaction, "id-producto").id,
            description="Draft product-to-ticket link from documented columns.",
        ),
    )
    service.create_relationship(
        workspace_id,
        RelationshipWriteRequest(
            name="sold at",
            inverse_name="sold",
            cardinality="one_to_many",
            source_entity_type_id=store.id,
            target_entity_type_id=transaction.id,
            source_property_id=_prop(store, "id-tienda").id,
            target_property_id=_prop(transaction, "id-tienda").id,
            description="Draft store-to-ticket link from documented columns.",
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Transaction count",
            slug="transaction-count",
            description="Count of documented ticket lines when Azure is connected. Not executable in this environment.",
            entity_type_id=transaction.id,
            aggregation="count",
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Recorded net revenue",
            slug="recorded-net-revenue",
            description=(
                "Placeholder for lakehouse Gold net revenue. Source columns required for a local sum are not fully "
                "declared as numeric amounts in Data Hub metadata. Do not treat this as a live financial result."
            ),
            entity_type_id=transaction.id,
            aggregation="count",
            definition_status="definition_only",
        ),
    )
    service.create_metric(
        workspace_id,
        MetricWriteRequest(
            name="Average ticket",
            slug="average-ticket",
            description="Documented Gold indicator gold_tique_medio is not served here. Definition only.",
            entity_type_id=transaction.id,
            aggregation="count",
            definition_status="definition_only",
        ),
    )
    service.validate(workspace_id)
    service.publish(
        workspace_id,
        PublishRequest(
            notes="Draft RetailSur semantic preparation. Mappings are unverified because Azure is not connected."
        ),
    )
    ontology.seed_key = "retailsur:ontology"
    session.flush()


def _dataset(datasets: DatasetService, workspace_id: str, slug: str):
    row = datasets.repo.get_dataset_by_slug(workspace_id, slug)
    if row is None:
        raise RuntimeError(f"Expected seeded dataset '{slug}' in workspace {workspace_id}.")
    return row


def _props_from_schema(
    datasets: DatasetService,
    workspace_id: str,
    dataset_id: str,
    specs: list[tuple[str, str, str, bool, bool]],
) -> list[PropertyInput]:
    schema = datasets.schema(workspace_id, dataset_id)
    by_name = {item.name: item for item in schema.columns}
    properties: list[PropertyInput] = []
    for index, (column_name, label, semantic, required, identifier) in enumerate(specs):
        column = by_name.get(column_name)
        properties.append(
            PropertyInput(
                name=label,
                slug=column_name.replace("_", "-"),
                semantic_type=semantic,  # type: ignore[arg-type]
                required=required,
                is_identifier=identifier,
                display_order=index,
                column_id=column.id if column else None,
            )
        )
    return properties


def _prop(entity, slug: str):
    match = next((item for item in entity.properties if item.slug == slug), None)
    if match is None:
        raise RuntimeError(f"Expected property {slug} on {entity.slug}")
    return match


PLACEHOLDER_METRIC_SLUGS = ("recorded-net-revenue", "average-ticket")


def _repair_retailsur_placeholder_metrics(session: Session, service: OntologyService) -> None:
    """Mark seeded RetailSur placeholders as definition-only without overwriting user edits."""
    workspace_id = RETAILSUR_ID
    if service.workspaces.repo.get_optional(workspace_id) is None:
        return
    ontology = service.repo.get_ontology(workspace_id)
    if ontology is None:
        return
    changed = False
    for slug in PLACEHOLDER_METRIC_SLUGS:
        metric = service.repo.get_metric_by_slug(ontology.id, slug)
        if metric is None:
            continue
        if metric.aggregation != "count" or metric.measure_property_id:
            continue
        if metric.definition_status != "definition_only":
            metric.definition_status = "definition_only"
            changed = True
    if changed:
        session.flush()
