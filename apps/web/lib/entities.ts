import { fetchJson, sendJson } from "@/lib/api";
import type {
  AgentEntityContext,
  AnalyticalFilter,
  EntityCatalog,
  EntitySegment,
  ObjectSearchHit,
  PublishedEntity,
  RecordDetail,
  RecordQueryResponse,
  RelatedQueryResponse,
} from "@/lib/types";

export function fetchEntities(workspaceId: string, revisionId?: string) {
  const suffix = revisionId ? `?revision_id=${encodeURIComponent(revisionId)}` : "";
  return fetchJson<EntityCatalog>(`/api/v1/workspaces/${workspaceId}/entities${suffix}`);
}

export function fetchEntity(workspaceId: string, entityId: string, revisionId?: string) {
  const suffix = revisionId ? `?revision_id=${encodeURIComponent(revisionId)}` : "";
  return fetchJson<PublishedEntity>(`/api/v1/workspaces/${workspaceId}/entities/${entityId}${suffix}`);
}

export function queryEntityRecords(
  workspaceId: string,
  entityId: string,
  body: {
    ontology_revision_id?: string | null;
    search?: string;
    filters?: AnalyticalFilter[];
    sort_property_id?: string | null;
    sort_dir?: "asc" | "desc";
    page?: number;
    page_size?: number;
    visible_property_ids?: string[];
  },
) {
  return sendJson<RecordQueryResponse>(
    `/api/v1/workspaces/${workspaceId}/entities/${entityId}/records/query`,
    "POST",
    body,
  );
}

export function fetchEntityRecord(workspaceId: string, entityId: string, identity: string, revisionId?: string) {
  const suffix = revisionId ? `?revision_id=${encodeURIComponent(revisionId)}` : "";
  return fetchJson<RecordDetail>(
    `/api/v1/workspaces/${workspaceId}/entities/${entityId}/records/${encodeURIComponent(identity)}${suffix}`,
  );
}

export function fetchEntityContext(workspaceId: string, entityId: string, identity: string) {
  return fetchJson<AgentEntityContext>(
    `/api/v1/workspaces/${workspaceId}/entities/${entityId}/records/${encodeURIComponent(identity)}/context`,
  );
}

export function queryRelatedRecords(
  workspaceId: string,
  entityId: string,
  identity: string,
  body: { relationship_id: string; direction?: "forward" | "inverse"; page?: number; page_size?: number; search?: string },
) {
  return sendJson<RelatedQueryResponse>(
    `/api/v1/workspaces/${workspaceId}/entities/${entityId}/records/${encodeURIComponent(identity)}/related/query`,
    "POST",
    body,
  );
}

export function searchWorkspaceObjects(workspaceId: string, query: string) {
  return sendJson<{ query: string; hits: ObjectSearchHit[]; truncated: boolean; warnings: string[] }>(
    `/api/v1/workspaces/${workspaceId}/entities/search`,
    "POST",
    { query, limit_per_entity: 5, limit: 20 },
  );
}

export function fetchSegments(workspaceId: string) {
  return fetchJson<{ segments: EntitySegment[] }>(`/api/v1/workspaces/${workspaceId}/entities/segments`);
}

export function createSegment(workspaceId: string, body: Record<string, unknown>) {
  return sendJson<EntitySegment>(`/api/v1/workspaces/${workspaceId}/entities/segments`, "POST", body);
}

export function patchSegment(workspaceId: string, segmentId: string, body: Record<string, unknown>) {
  return sendJson<EntitySegment>(`/api/v1/workspaces/${workspaceId}/entities/segments/${segmentId}`, "PATCH", body);
}

export function duplicateSegment(workspaceId: string, segmentId: string) {
  return sendJson<EntitySegment>(
    `/api/v1/workspaces/${workspaceId}/entities/segments/${segmentId}/duplicate`,
    "POST",
  );
}

export function deleteSegment(workspaceId: string, segmentId: string) {
  return sendJson<void>(`/api/v1/workspaces/${workspaceId}/entities/segments/${segmentId}`, "DELETE");
}

export function recordHref(workspaceSlug: string, entitySlug: string, identity: string) {
  return `/w/${workspaceSlug}/customers/${entitySlug}/${encodeURIComponent(identity)}`;
}

export function entityHref(workspaceSlug: string, entitySlug?: string) {
  return entitySlug ? `/w/${workspaceSlug}/customers/${entitySlug}` : `/w/${workspaceSlug}/customers`;
}

export function parseEntityRoute(route: string): { entitySlug?: string; recordIdentity?: string } {
  const parts = route.split("/").filter(Boolean);
  if (parts[0] !== "customers") return {};
  return {
    entitySlug: parts[1] ? decodeURIComponent(parts[1]) : undefined,
    recordIdentity: parts[2] ? decodeURIComponent(parts.slice(2).join("/")) : undefined,
  };
}
