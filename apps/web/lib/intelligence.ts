import { fetchJson, sendJson, apiUrl } from "@/lib/api";
import type {
  AnalysisRequest,
  AnalysisResponse,
  AnalyticalQuery,
  AnalyticalResult,
  AnalyticalView,
  DrilldownResponse,
  ExecutionMode,
  PublishedMetric,
  RelationshipResponse,
} from "@/lib/types";

export function fetchIntelligenceMetrics(workspaceId: string, revisionId?: string) {
  const suffix = revisionId ? `?revision_id=${encodeURIComponent(revisionId)}` : "";
  return fetchJson<{ metrics: PublishedMetric[] }>(
    `/api/v1/workspaces/${workspaceId}/intelligence/metrics${suffix}`,
  );
}

export function analyzeMetric(workspaceId: string, request: AnalysisRequest, refresh = false) {
  const suffix = refresh ? "?refresh=true" : "";
  return sendJson<AnalysisResponse>(`/api/v1/workspaces/${workspaceId}/intelligence/analyze${suffix}`, "POST", request);
}

export function relateMetrics(workspaceId: string, x: AnalyticalQuery, y: AnalyticalQuery) {
  return sendJson<RelationshipResponse>(`/api/v1/workspaces/${workspaceId}/intelligence/relationship`, "POST", { x, y });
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

function currencyOf(unit: string | null | undefined, currency: string | null | undefined): string | null {
  return currency || (unit && /^[A-Z]{3}$/.test(unit) ? unit : null);
}

/** Large figures without cents, small ones with at most two decimals. The exact value stays in tables and exports. */
export function formatHeadline(value: string | number | null, unit?: string | null, currency?: string | null): string {
  if (value == null) return "No records";
  const amount = Number(value);
  if (Number.isNaN(amount)) return String(value);
  const code = currencyOf(unit, currency);
  const digits = { maximumFractionDigits: Math.abs(amount) >= 1000 ? 0 : 2 };
  if (code) return new Intl.NumberFormat("en-GB", { style: "currency", currency: code, ...digits, minimumFractionDigits: 0 }).format(amount);
  const text = new Intl.NumberFormat("en-GB", digits).format(amount);
  return unit ? (unit === "%" ? `${text}%` : `${text} ${unit}`) : text;
}

/** Axis ticks and dense labels. */
export function formatCompact(value: number, unit?: string | null, currency?: string | null): string {
  const code = currencyOf(unit, currency);
  const big = Math.abs(value) >= 10_000;
  const text = new Intl.NumberFormat("en-GB", {
    ...(code ? { style: "currency" as const, currency: code, minimumFractionDigits: 0 } : {}),
    ...(big ? { notation: "compact" as const, maximumFractionDigits: 1 } : { maximumFractionDigits: Math.abs(value) >= 100 ? 0 : 2 }),
  }).format(value);
  return unit === "%" ? `${text}%` : text;
}

export function formatPercent(share: number | null): string {
  if (share == null) return "";
  return `${share > 0 ? "+" : ""}${new Intl.NumberFormat("en-GB", { style: "percent", maximumFractionDigits: 1 }).format(share)}`;
}

/** A change as a signed amount. Percentages change by points, not by percent. */
export function formatChange(value: number, unit?: string | null, currency?: string | null): string {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  if (unit === "%") return `${sign}${new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 }).format(Math.abs(value))} points`;
  return `${sign}${formatCompact(Math.abs(value), unit, currency)}`;
}

const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const DAY_YEAR = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const WEEKDAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const MONTH = new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });

/** Series keys are days, ISO weeks, months or category names. Only the first three change. */
export function formatKey(key: string, long = false): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(key)) return (long ? WEEKDAY : DAY).format(new Date(`${key}T00:00:00Z`));
  if (/^\d{4}-W\d{2}$/.test(key)) return long ? `Week ${Number(key.slice(6))}, ${key.slice(0, 4)}` : `W${Number(key.slice(6))}`;
  if (/^\d{4}-\d{2}$/.test(key)) return MONTH.format(new Date(`${key}-01T00:00:00Z`));
  return key;
}

export function formatRange(from?: string | null, to?: string | null): string {
  if (!from && !to) return "All available data";
  const day = (value: string) => DAY_YEAR.format(new Date(`${value}T00:00:00Z`));
  if (!from) return `Until ${day(to!)}`;
  if (!to) return `Since ${day(from)}`;
  return from === to ? day(from) : `${day(from)} to ${day(to)}`;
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
