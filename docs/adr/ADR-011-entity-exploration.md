# ADR-011: Read-first enterprise entity exploration, published semantic identity and relationship navigation

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-006, ADR-009, ADR-010

## Context

Sprint 06 must let operators browse published business objects (guests, bookings, customers, products) without creating a CRM system of record, duplicating lakehouse rows in SQLite, or consuming unpublished ontology drafts.

## Decision

1. **Read-first semantic view.** The Entity Explorer resolves workspace → published ontology revision → entity type → confirmed identity → pinned dataset version → authorized provider. It does not create, edit or delete source records. CRM write-back remains out of scope.
2. **Published identity only.** Record URLs use the confirmed identity property from the selected revision. Missing or duplicate identities are explained; the first duplicate is never chosen silently. Draft ontology edits do not change published meaning.
3. **One-hop relationships.** Navigation uses declared ontology relationships in forward and inverse directions. No multi-hop graph query, inferred joins or graph database.
4. **Application state is configuration.** SQLite stores saved segments, display preferences and presentation settings. It does not store copies of customers, bookings or transactions.
5. **Intelligence is reused.** Contextual metrics call the Sprint 05 engine with an explicit scope filter. Unsupported relationships omit the metric rather than inventing a total.
6. **NYC 311 stays legacy.** Agency-as-entity is not part of this engine.

## Alternatives

- Clone Attio/Salesforce with write-back — rejected (Track C is not the system of record).
- Consume the working draft — rejected (unpublished meaning would leak).
- Graph database / Elasticsearch — rejected (bounded local files plus future Azure providers are enough).

## Consequences

Horizon is fully explorable from synthetic fixtures. RetailSur shows published entity definitions with honest unconnected states. Future Foundry sessions receive a typed entity context contract without raw customer payloads by default.
