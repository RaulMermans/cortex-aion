import { fetchJson, sendJson, apiUrl } from "@/lib/api";
import type {
  AnalyticalQuery,
  AnalyticalResult,
  AnalyticalView,
  DrilldownResponse,
  ExecutionMode,
  OverviewResponse,
  PublishedMetric,
} from "@/lib/types";

export function fetchIntelligenceMetrics(workspaceId: string, revisionId?: string) {
  const suffix = revisionId ? `?revision_id=${encodeURIComponent(revisionId)}` : "";
  return fetchJson<{ metrics: PublishedMetric[] }>(
    `/api/v1/workspaces/${workspaceId}/intelligence/metrics${suffix}`,
  );
}

export function fetchOverviewAnalytics(workspaceId: string) {
  return fetchJson<OverviewResponse>(`/api/v1/workspaces/${workspaceId}/intelligence/overview`);
}

export function queryMetric(workspaceId: string, query: AnalyticalQuery) {
  return sendJson<AnalyticalResult>(`/api/v1/workspaces/${workspaceId}/intelligence/query`, "POST", query);
}

export function drilldownMetric(workspaceId: string, body: AnalyticalQuery & { group_key?: string; page?: number; page_size?: number }) {
  return sendJson<DrilldownResponse>(`/api/v1/workspaces/${workspaceId}/intelligence/drilldown`, "POST", body);
}

export function fetchViews(workspaceId: string) {
  return fetchJson<{ views: AnalyticalView[] }>(`/api/v1/workspaces/${workspaceId}/intelligence/views`);
}

export function createView(
  workspaceId: string,
  body: {
    name: string;
    description?: string;
    metric_id: string;
    ontology_revision_id?: string | null;
    query: AnalyticalQuery;
    chart_type: AnalyticalView["chart_type"];
  },
) {
  return sendJson<AnalyticalView>(`/api/v1/workspaces/${workspaceId}/intelligence/views`, "POST", body);
}

export function patchView(workspaceId: string, viewId: string, body: Record<string, unknown>) {
  return sendJson<AnalyticalView>(`/api/v1/workspaces/${workspaceId}/intelligence/views/${viewId}`, "PATCH", body);
}

export function duplicateView(workspaceId: string, viewId: string) {
  return sendJson<AnalyticalView>(
    `/api/v1/workspaces/${workspaceId}/intelligence/views/${viewId}/duplicate`,
    "POST",
  );
}

export function deleteView(workspaceId: string, viewId: string) {
  return sendJson<void>(`/api/v1/workspaces/${workspaceId}/intelligence/views/${viewId}`, "DELETE");
}

export async function exportAnalysis(workspaceId: string, query: AnalyticalQuery, format: "csv" | "json") {
  const response = await fetch(apiUrl(`/api/v1/workspaces/${workspaceId}/intelligence/export`), {
    method: "POST",
    cache: "no-store",
    headers: { Accept: "*/*", "Content-Type": "application/json" },
    body: JSON.stringify({ ...query, format }),
  });
  if (!response.ok) {
    throw new Error("Export failed.");
  }
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="([^"]+)"/);
  return { blob, filename: match?.[1] ?? `metric.${format}` };
}

export function formatIndicator(result: AnalyticalResult): string {
  if (result.status === "incomplete_definition") return "Definition only";
  if (result.status === "undefined") return "Undefined";
  if (result.status === "empty") return "No matching records";
  if (result.status === "unpublished") return "Unpublished";
  if (result.status !== "ok" || result.value == null) return result.message ?? result.status.replaceAll("_", " ");
  return formatValue(result.value, result.unit, result.currency);
}

export function formatValue(value: string | null, unit: string | null, currency: string | null): string {
  if (value == null) return "—";
  const code = currency || (unit && /^[A-Z]{3}$/.test(unit) ? unit : null);
  if (code) {
    const amount = Number(value);
    if (!Number.isNaN(amount)) {
      return new Intl.NumberFormat("en-GB", { style: "currency", currency: code, maximumFractionDigits: 4 }).format(amount);
    }
    return `${code} ${value}`;
  }
  const numeric = Number(value);
  if (!Number.isNaN(numeric) && unit && !/^[A-Z]{3}$/.test(unit)) {
    return `${new Intl.NumberFormat("en-GB").format(numeric)} ${unit}`;
  }
  if (!Number.isNaN(numeric)) return new Intl.NumberFormat("en-GB").format(numeric);
  return value;
}

export function statusTone(status: string): "accent" | "warn" | "neutral" | "muted" {
  if (status === "ok") return "accent";
  if (status === "empty" || status === "undefined") return "neutral";
  if (status === "incomplete_definition" || status === "unpublished") return "muted";
  return "warn";
}

const MODE_LABEL: Record<ExecutionMode, string> = {
  live: "Live",
  historical: "Historical",
  synthetic: "Synthetic",
  uploaded: "Uploaded file",
  definition_only: "Definition only",
  unavailable: "Unavailable",
  blocked: "Blocked",
};

export function modeLabel(mode: string): string {
  return MODE_LABEL[mode as ExecutionMode] ?? mode.replaceAll("_", " ");
}

export function modeTone(mode: ExecutionMode): "accent" | "warn" | "neutral" | "muted" {
  if (mode === "live") return "accent";
  if (mode === "unavailable" || mode === "blocked") return "warn";
  return mode === "definition_only" ? "muted" : "neutral";
}

/** One line that says where a connected value came from. Empty for local datasets. */
export function sourceLine(result: AnalyticalResult): string {
  const source = result.provenance;
  if (!source?.source_resource) return "";
  return [
    source.source_resource,
    source.source_version ? `version ${source.source_version}` : null,
    source.data_from && source.data_through ? `data from ${source.data_from} to ${source.data_through}` : null,
    source.observed_at ? `read ${formatTime(source.observed_at)}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

export function formatTime(value: string): string {
  return `${value.replace("T", " ").slice(0, 16)} UTC`;
}
