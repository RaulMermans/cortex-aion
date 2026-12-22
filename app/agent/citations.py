"""Validate assistant citations against evidence retrieved in the same turn."""
from __future__ import annotations

import re
from typing import Iterable

from app.agent.schemas import EvidenceReference, MessageCitation

# Models also put several ids in one marker: [cite:ev_a, ev_b].
CITE_PATTERN = re.compile(r"\[cite:\s*([A-Za-z0-9_-]{4,80}(?:\s*,\s*(?:cite:)?\s*[A-Za-z0-9_-]{4,80})*)\s*\]")


def assign_evidence_ids(references: list[EvidenceReference], execution_id: str) -> list[EvidenceReference]:
    assigned: list[EvidenceReference] = []
    for index, item in enumerate(references, start=1):
        payload = item.model_dump()
        payload["id"] = payload.get("id") or f"ev_{execution_id[:8]}_{index}"
        assigned.append(EvidenceReference.model_validate(payload))
    return assigned


def parse_and_validate_citations(
    content: str, retrieved: Iterable[EvidenceReference]
) -> tuple[str, list[MessageCitation]]:
    by_id = {item.id: item for item in retrieved if item.id}
    citations: list[MessageCitation] = []
    seen: set[str] = set()
    cited = [
        part.strip().removeprefix("cite:").strip() for match in CITE_PATTERN.finditer(content or "") for part in match.group(1).split(",")
    ]
    for evidence_id in cited:
        if evidence_id in seen:
            continue
        seen.add(evidence_id)
        item = by_id.get(evidence_id)
        if item is None:
            continue
        citations.append(
            MessageCitation(
                evidence_id=evidence_id,
                verified=True,
                kind=item.kind,
                title=item.title,
                provenance=item.provenance,
                ontology_revision_id=item.ontology_revision_id,
                dataset_version_id=item.dataset_version_id,
            )
        )
    cleaned = CITE_PATTERN.sub("", content or "").strip()
    return cleaned, citations
