import { fetchJson, sendJson } from "@/lib/api";
import type { BindingSummary, ConnectionDetail, ConnectionSummary, IntegrationAsset } from "@/lib/types";

export function fetchBindings() {
  return fetchJson<{ bindings: BindingSummary[] }>("/api/v1/integrations/bindings");
}

export function fetchConnections(workspaceId: string, query = "") {
  const suffix = query ? `?q=${encodeURIComponent(query)}` : "";
  return fetchJson<{ connections: ConnectionSummary[] }>(`/api/v1/workspaces/${workspaceId}/connections${suffix}`);
}

export function fetchConnection(workspaceId: string, connectionId: string) {
  return fetchJson<ConnectionDetail>(`/api/v1/workspaces/${workspaceId}/connections/${connectionId}`);
}

export function createConnection(workspaceId: string, payload: Record<string, unknown>) {
  return sendJson<ConnectionDetail>(`/api/v1/workspaces/${workspaceId}/connections`, "POST", payload);
}

export function patchConnection(workspaceId: string, connectionId: string, payload: Record<string, unknown>) {
  return sendJson<ConnectionDetail>(`/api/v1/workspaces/${workspaceId}/connections/${connectionId}`, "PATCH", payload);
}

export function verifyConnection(workspaceId: string, connectionId: string) {
  return sendJson<ConnectionDetail>(`/api/v1/workspaces/${workspaceId}/connections/${connectionId}/verify`, "POST");
}

export function discoverAssets(workspaceId: string, connectionId: string) {
  return fetchJson<{ assets: IntegrationAsset[] }>(`/api/v1/workspaces/${workspaceId}/connections/${connectionId}/assets`);
}

export function inspectAsset(workspaceId: string, connectionId: string, assetId: string) {
  return fetchJson<IntegrationAsset>(
    `/api/v1/workspaces/${workspaceId}/connections/${connectionId}/assets/${encodeURIComponent(assetId)}`,
  );
}

export function registerAsset(workspaceId: string, connectionId: string, assetId: string, payload: Record<string, unknown>) {
  return sendJson(
    `/api/v1/workspaces/${workspaceId}/connections/${connectionId}/assets/${encodeURIComponent(assetId)}/register`,
    "POST",
    payload,
  );
}

export function fetchConnectionOperations(workspaceId: string, connectionId: string) {
  return fetchJson<{ runs?: Record<string, unknown>[] }>(
    `/api/v1/workspaces/${workspaceId}/connections/${connectionId}/operations`,
  );
}

export function statusTone(status: string): "accent" | "warn" | "muted" | "neutral" {
  if (status === "operational" || status === "verified") return "accent";
  if (status === "disabled" || status === "unverified" || status === "not_configured") return "muted";
  if (["unavailable", "degraded", "failed", "restricted", "compute_unavailable"].includes(status)) return "warn";
  return "neutral";
}
