import { fetchJson, sendJson } from "@/lib/api";
import type {
  EvidenceProvenance,
  FreshnessStatus,
  LineageGraph,
  ObservedRuns,
  OperationalAlert,
  OperationsOverview,
  OpsObservation,
  PipelineDetail,
  PipelineRunDetail,
  PipelineRunSummary,
  PipelineSummary,
  ProviderHealthItem,
  QualityOverview,
} from "@/lib/types";

export function fetchOpsOverview(workspaceId: string) {
  return fetchJson<OperationsOverview>(`/api/v1/workspaces/${workspaceId}/operations/overview`);
}

export function fetchPipelines(workspaceId: string) {
  return fetchJson<{ pipelines: PipelineSummary[] }>(`/api/v1/workspaces/${workspaceId}/operations/pipelines`);
}

export function fetchPipeline(workspaceId: string, pipelineId: string) {
  return fetchJson<PipelineDetail>(`/api/v1/workspaces/${workspaceId}/operations/pipelines/${pipelineId}`);
}

export function fetchPipelineRuns(workspaceId: string, pipelineId: string) {
  return fetchJson<{ runs: PipelineRunSummary[] }>(
    `/api/v1/workspaces/${workspaceId}/operations/pipelines/${pipelineId}/runs`,
  );
}

export function fetchRun(workspaceId: string, runId: string) {
  return fetchJson<PipelineRunDetail>(`/api/v1/workspaces/${workspaceId}/operations/runs/${runId}`);
}

export function fetchLineage(workspaceId: string, assetId?: string) {
  const suffix = assetId ? `?asset_id=${encodeURIComponent(assetId)}` : "";
  return fetchJson<LineageGraph>(`/api/v1/workspaces/${workspaceId}/operations/lineage${suffix}`);
}

export function fetchQuality(workspaceId: string) {
  return fetchJson<QualityOverview>(`/api/v1/workspaces/${workspaceId}/operations/quality`);
}

export function fetchFreshness(workspaceId: string) {
  return fetchJson<{ datasets: FreshnessStatus[] }>(`/api/v1/workspaces/${workspaceId}/operations/freshness`);
}

export function fetchAlerts(workspaceId: string) {
  return fetchJson<{ alerts: OperationalAlert[] }>(`/api/v1/workspaces/${workspaceId}/operations/alerts`);
}

export function acknowledgeAlert(workspaceId: string, alertId: string) {
  return sendJson<OperationalAlert>(
    `/api/v1/workspaces/${workspaceId}/operations/alerts/${alertId}/acknowledge`,
    "POST",
    {},
  );
}

export function fetchOpsProviders(workspaceId: string) {
  return fetchJson<{ providers: ProviderHealthItem[] }>(
    `/api/v1/workspaces/${workspaceId}/operations/providers`,
  );
}

export function fetchObservedRuns(workspaceId: string) {
  return fetchJson<ObservedRuns>(`/api/v1/workspaces/${workspaceId}/operations/observed-runs`);
}

/** Asks the provider now. It reads run history and never starts a pipeline. */
export function refreshObservedRuns(workspaceId: string) {
  return sendJson<ObservedRuns>(`/api/v1/workspaces/${workspaceId}/operations/observed-runs/refresh`, "POST", {});
}

export function fetchObservations(workspaceId: string) {
  return fetchJson<{ observations: OpsObservation[] }>(
    `/api/v1/workspaces/${workspaceId}/operations/observations`,
  );
}

export function provenanceLabel(kind: EvidenceProvenance | string): string {
  return kind.replaceAll("_", " ");
}

export function provenanceTone(kind: string): "accent" | "warn" | "neutral" | "muted" {
  if (kind === "locally_observed") return "accent";
  if (kind === "historical_documented") return "neutral";
  if (kind === "synthetic_demonstration") return "muted";
  if (kind === "verified_live") return "accent";
  return "warn";
}

export function statusTone(status: string): "accent" | "warn" | "neutral" | "muted" {
  if (status === "succeeded" || status === "fresh" || status === "pass" || status === "verified") return "accent";
  if (status === "failed" || status === "stale" || status === "fail" || status === "error") return "warn";
  if (status === "unknown" || status === "not_evaluated" || status === "approaching") return "neutral";
  return "muted";
}

export function formatUnknown(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "Unknown";
  return String(value);
}
