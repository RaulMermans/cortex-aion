import { fetchJson, sendJson } from "@/lib/api";
import type {
  OntologyDocument,
  OntologyEntity,
  OntologyGraph,
  OntologyMetric,
  OntologyRelationship,
  OntologyRevision,
  ValidationReport,
} from "@/lib/types";

export function fetchOntology(workspaceId: string) {
  return fetchJson<OntologyDocument>(`/api/v1/workspaces/${workspaceId}/ontology`);
}

export function fetchOntologyGraph(workspaceId: string) {
  return fetchJson<OntologyGraph>(`/api/v1/workspaces/${workspaceId}/ontology/graph`);
}

export function validateOntology(workspaceId: string) {
  return sendJson<ValidationReport>(`/api/v1/workspaces/${workspaceId}/ontology/validate`, "POST");
}

export function publishOntology(workspaceId: string, notes?: string) {
  return sendJson<OntologyRevision>(`/api/v1/workspaces/${workspaceId}/ontology/publish`, "POST", { notes });
}

export function fetchRevisions(workspaceId: string) {
  return fetchJson<{ revisions: OntologyRevision[] }>(`/api/v1/workspaces/${workspaceId}/ontology/revisions`);
}

export function fetchRevision(workspaceId: string, revisionId: string) {
  return fetchJson<OntologyRevision>(`/api/v1/workspaces/${workspaceId}/ontology/revisions/${revisionId}`);
}

export function createEntity(workspaceId: string, body: Record<string, unknown>) {
  return sendJson<OntologyEntity>(`/api/v1/workspaces/${workspaceId}/ontology/entities`, "POST", body);
}

export function patchEntity(workspaceId: string, entityId: string, body: Record<string, unknown>) {
  return sendJson<OntologyEntity>(`/api/v1/workspaces/${workspaceId}/ontology/entities/${entityId}`, "PATCH", body);
}

export function archiveEntity(workspaceId: string, entityId: string) {
  return sendJson<OntologyEntity>(`/api/v1/workspaces/${workspaceId}/ontology/entities/${entityId}/archive`, "POST");
}

export function migrateMapping(workspaceId: string, entityId: string, datasetVersionId: string) {
  return sendJson<OntologyEntity>(
    `/api/v1/workspaces/${workspaceId}/ontology/entities/${entityId}/mapping/migrate`,
    "POST",
    { dataset_version_id: datasetVersionId },
  );
}

export function createRelationship(workspaceId: string, body: Record<string, unknown>) {
  return sendJson<OntologyRelationship>(`/api/v1/workspaces/${workspaceId}/ontology/relationships`, "POST", body);
}

export function createMetric(workspaceId: string, body: Record<string, unknown>) {
  return sendJson<OntologyMetric>(`/api/v1/workspaces/${workspaceId}/ontology/metrics`, "POST", body);
}

export function mappingLabel(status: string | null | undefined) {
  if (!status) return "Unmapped";
  if (status === "validated") return "Validated";
  if (status === "needs_review") return "Needs review";
  if (status === "unavailable_for_validation") return "Unavailable for validation";
  if (status === "invalid") return "Invalid";
  if (status === "draft") return "Draft";
  return status.replaceAll("_", " ");
}

export function mappingTone(status: string | null | undefined): "accent" | "warn" | "neutral" | "muted" {
  if (status === "validated") return "accent";
  if (status === "invalid" || status === "needs_review") return "warn";
  if (!status) return "muted";
  return "neutral";
}
