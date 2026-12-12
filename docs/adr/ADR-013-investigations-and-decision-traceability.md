# ADR-013: Persistent investigations, immutable evidence snapshots and decision traceability

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-006, ADR-007, ADR-010, ADR-012

## Context

Sprint 08 must let users move from an analytical or operational observation to a documented investigation without inventing an agent runtime or duplicating Azure. Historical evidence must remain meaningful after datasets and ontology revisions change.

## Decision

1. **Investigations are application state.** Cases, hypotheses, findings, decisions, follow-ups and activity live in SQLite. They are not lakehouse tables and not an event-sourcing engine.
2. **Evidence snapshots are immutable.** The browser identifies a resource or query. The server authorizes it, resolves the current bounded result, and stores a compact snapshot (identity, revision, dataset version, provenance, timestamps, limitations). Later metric changes do not rewrite captured evidence. Users attach a new observation instead.
3. **Provenance is reused.** `locally_observed`, `historical_documented`, `synthetic_demonstration`, `verified_live`, `unavailable`. User-authored notes are labelled user-provided and are never treated as verified application observations. External catalog references are not automatically historical documentation.
4. **Decisions do not execute.** A recorded decision is a traceable application record for Sprint 10 to consume. Follow-up completion is a user-recorded state change, not proof of an external action.
5. **Agent context is a typed contract.** `GET .../investigations/{id}/context` exposes bounded references. User text is untrusted. The Foundry agent remains `not_configured`.

## Alternatives

- Recalculate historical evidence on each view — rejected (destroys traceability).
- Trust client-supplied metric values — rejected (integrity).
- Clone the NYC 311 investigation UI into product workspaces — rejected (legacy-only academic route).

## Consequences

The Investigations module is operational locally without Azure or Foundry. Snapshot size is bounded. Lineage and published mapping alerts remain revision-aware so investigation evidence is not silently pointed at the latest version.
