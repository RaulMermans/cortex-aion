# ADR-004: Mock versus live execution

- Status: Accepted
- Date: 2026-12-11

## Context

Demo mode is required for local and CI. Silent fallback would falsify operations reviews.

## Decision

`CORTEX_MODE` is `demo` or `azure` only. Azure failures return HTTP 503 with a generic message. Capabilities and UI labels must match actual provider state. No simulated “connected to Azure” banners.

## Alternatives

- Auto-fallback to demo — rejected (unsafe, dishonest).
- Demo-only forever — rejected (blocks v1.0).

## Consequences

Tests assert 503 paths never contain demo provenance. CI stays on demo.
