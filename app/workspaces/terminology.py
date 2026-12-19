"""Resolve display terminology from overrides and published ontology labels."""
from __future__ import annotations

from typing import Any

from app.workspaces.schemas import ResolvedTerminology, TerminologyOverrides
from app.workspaces.templates import default_terminology_for

CONCEPT_SLUGS = {
    "customer": {"customer", "customers", "guest", "guests"},
    "transaction": {"transaction", "transactions", "sale", "sales", "booking", "bookings", "order", "orders"},
    "location": {"location", "locations", "store", "stores", "property", "properties"},
    "offering": {"offering", "offerings", "product", "products", "service", "services"},
}


def resolve_terminology(
    *,
    industry: str,
    overrides: TerminologyOverrides,
    published_entities: list[dict[str, Any]] | None = None,
) -> ResolvedTerminology:
    defaults = default_terminology_for(industry)
    source = {key: "industry_default" for key in defaults}
    resolved = dict(defaults)
    for entity in published_entities or []:
        slug = str(entity.get("slug") or "").lower()
        name = str(entity.get("name") or "").strip()
        if not slug or not name:
            continue
        for concept, slugs in CONCEPT_SLUGS.items():
            if slug in slugs:
                resolved[concept] = name
                source[concept] = "published_ontology"
    override_data = overrides.model_dump()
    for concept, value in override_data.items():
        if not value:
            continue
        resolved[concept] = value
        source[concept] = "override"
    return ResolvedTerminology(
        customer=resolved["customer"],
        transaction=resolved["transaction"],
        location=resolved["location"],
        offering=resolved["offering"],
        source=source,
    )
