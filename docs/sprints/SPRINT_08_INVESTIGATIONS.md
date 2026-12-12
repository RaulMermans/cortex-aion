# Sprint 08 — Business Investigations & Decision Center

## Objective

Build a workspace-scoped, evidence-driven investigation and decision environment. NYC 311 remains a legacy academic route and is not migrated into the product.

## Scope

Investigation lifecycle, immutable evidence snapshots, hypotheses, findings, decisions, follow-ups, activity, structured reports, cross-module attachment, and a typed future-agent context contract.

## Dependencies

Sprints 02–07.

## Tasks

S08-T01 baseline and Sprint 07 lineage/provenance/seeding corrections · T02 persistence · T03 evidence engine · T04 reasoning records · T05 RetailSur/Horizon demonstrations · T06 product UI · T07 reports and agent context · T08 verification.

## Deliverables

Investigations hub and workspace, FastAPI contracts under `/api/v1/workspaces/{id}/investigations`, Alembic `0007_investigations`, ADR-013.

## Acceptance

Users can create investigations, attach server-resolved evidence, record hypotheses/findings/decisions, export reports, and reopen archived cases. Workspace isolation holds. NYC 311 legacy routes still pass. No Azure credentials or local LLM runtime.

## Exclusions

Foundry agent chat, autonomous investigation, automated root-cause, action execution, public deployment.
