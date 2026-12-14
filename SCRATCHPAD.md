# Scratchpad

## Current sprint
Sprint 09B — first Foundry runtime bridge; partial. Live application handshake verified; business tool lifecycle, bounded context transport and evaluation remain pending.

## Decisions
- Existing prompt agent is authored in Foundry. No parallel runtime or silent fallback.
- Explicit process configuration; default local development is offline.
- Native conversation reference is persisted per owner-private conversation.
- Initial handshake sends user text only; do not send sensitive data. Business context and read-only function transport are next.

## Portal agent snapshot
- Active v2 definition captured under `azure/foundry/`, sanitized. Portal remains authoritative; no automatic synchronization yet.
- Optional operator-run provider smoke check: `python -m scripts.smoke_foundry`.

## Cloud preparation (parallel operator task)
- Operator verified private Azure API deployment, health endpoint and a completed non-demonstration Foundry application turn via system-assigned managed identity.
- Manual OIDC GitHub deployment succeeded on 2026-12-14 (all three jobs passed, revision readiness reported). Automatic API deployment has been enabled by operator; automatic API deployment and subsequent frontend-to-API-to-Foundry execution verified by operator and CI.
- API uses demo data, ephemeral storage, and 0–1 replicas. Public access remains blocked on inbound authorization and persistence.
- Private frontend deployed in the same environment; operator verified HTTP 200, backend health, synthetic workspace and completed Foundry turn. Both apps scale 0–1. GitHub OAuth/Easy Auth configured on frontend. Single-owner HTTP access gate proposed; actual OAuth and unauthorized-user denial not yet verified.

## Remaining
- Register read-only tools and connect bounded workspace context, evidence, and function-call lifecycle.
- Reconcile provider readiness surfaces, version synchronization, production identity, consumption controls, streaming and evaluations.
- Validate and publish the owner-gated frontend image, then verify real OAuth and unauthorized-user denial before external demo access. See `docs/integrations/AZURE_PRIVATE_WEB.md`.

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Storage persistence and Azure operator-side verification remain open.
