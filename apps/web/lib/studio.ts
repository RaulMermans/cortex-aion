import { workspaceHref } from "@/lib/modules";
import type { AnalysisRequest, AnalyticalFilter, AnalyticalQuery, ChartType, CompareWith, PeriodPreset } from "@/lib/types";

/** Everything the Analytics Studio needs to show an analysis again. It lives in the address, so links and Back work. */
export type StudioState = {
  metric: string | null;
  period: PeriodPreset | "custom" | null;
  from: string | null;
  to: string | null;
  compare: CompareWith;
  dateProperty: string | null;
  grain: "day" | "week" | "month" | null;
  group: string | null;
  split: string | null;
  filters: AnalyticalFilter[];
  chart: ChartType | null;
};

export const PERIODS: [PeriodPreset, string][] = [
  ["7d", "Last 7 days"],
  ["28d", "Last 4 weeks"],
  ["91d", "Last 13 weeks"],
  ["364d", "Last 52 weeks"],
  ["all", "All data"],
];
export const COMPARISONS: [CompareWith, string][] = [
  ["previous_period", "Earlier period"],
  ["previous_year", "Same period last year"],
  ["none", "No comparison"],
];
const OPERATORS = ["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"];

function oneOf<T extends string>(value: string | null, allowed: readonly T[]): T | null {
  return allowed.includes(value as T) ? (value as T) : null;
}

export function readStudio(params: URLSearchParams): StudioState {
  let filters: AnalyticalFilter[] = [];
  try {
    const raw: unknown = JSON.parse(params.get("filters") ?? "[]");
    if (Array.isArray(raw)) {
      filters = raw
        .filter((item) => item && typeof item.property_id === "string" && OPERATORS.includes(item.operator))
        .slice(0, 8)
        .map((item) => ({ property_id: item.property_id, operator: item.operator, value: item.value }));
    }
  } catch {
    /* A damaged link opens without its filters. */
  }
  const day = (name: string) => (/^\d{4}-\d{2}-\d{2}$/.test(params.get(name) ?? "") ? params.get(name) : null);
  return {
    metric: params.get("metric"),
    period: oneOf(params.get("period"), ["7d", "28d", "91d", "364d", "all", "custom"]),
    from: day("from"),
    to: day("to"),
    compare: oneOf(params.get("compare"), ["none", "previous_period", "previous_year"]) ?? "none",
    dateProperty: params.get("date"),
    grain: oneOf(params.get("by"), ["day", "week", "month"]),
    group: params.get("group"),
    split: params.get("split"),
    filters,
    chart: oneOf(params.get("chart"), ["kpi", "line", "bar", "bar_horizontal", "table", "bar_stacked", "heatmap"]),
  };
}

export function writeStudio(state: StudioState): string {
  const params = new URLSearchParams();
  const put = (name: string, value: string | null | undefined) => value && params.set(name, value);
  put("metric", state.metric);
  put("period", state.period);
  if (state.period === "custom") {
    put("from", state.from);
    put("to", state.to);
  }
  if (state.compare !== "none") put("compare", state.compare);
  put("date", state.dateProperty);
  put("by", state.grain);
  put("group", state.group);
  put("split", state.split);
  if (state.filters.length) put("filters", JSON.stringify(state.filters));
  put("chart", state.chart);
  return params.toString();
}

export function fromQuery(query: AnalyticalQuery, chart: ChartType | null = null, compare: CompareWith = "none"): StudioState {
  return {
    metric: query.metric_id,
    period: query.date_from || query.date_to ? "custom" : query.date_property_id ? "all" : null,
    from: query.date_from ?? null,
    to: query.date_to ?? null,
    compare,
    dateProperty: query.date_property_id ?? null,
    grain: query.time_granularity ?? null,
    group: query.group_by_property_ids?.[0] ?? null,
    split: query.split_by_property_id ?? null,
    filters: query.filters ?? [],
    chart,
  };
}

export function studioHref(slug: string, query: AnalyticalQuery, chart: ChartType | null = null, compare: CompareWith = "none") {
  return `${workspaceHref(slug, "intelligence")}?${writeStudio(fromQuery(query, chart, compare))}`;
}

export function toRequest(state: StudioState, revision: string | null): AnalysisRequest {
  const relative = state.period && state.period !== "custom" ? state.period : null;
  return {
    metric_id: state.metric ?? "",
    ontology_revision_id: revision,
    group_by_property_ids: !state.grain && state.group ? [state.group] : [],
    split_by_property_id: state.split,
    filters: state.filters,
    date_property_id: state.dateProperty,
    date_from: relative ? null : state.from,
    date_to: relative ? null : state.to,
    time_granularity: state.grain,
    period: relative,
    compare: state.compare,
  };
}

/** Narrows a query to the time bucket or group a person selected in a chart. */
export function atPoint(query: AnalyticalQuery, key: string, split: string | null): AnalyticalQuery {
  const next: AnalyticalQuery = { ...query, time_granularity: null, group_by_property_ids: [], split_by_property_id: null };
  const filters = [...(query.filters ?? [])];
  if (query.time_granularity) {
    const [from, to] = bucketRange(key, query.time_granularity);
    next.date_from = query.date_from && query.date_from > from ? query.date_from : from;
    next.date_to = query.date_to && query.date_to < to ? query.date_to : to;
  } else if (query.group_by_property_ids?.[0]) {
    filters.push(equals(query.group_by_property_ids[0], key));
  }
  if (split && query.split_by_property_id) filters.push(equals(query.split_by_property_id, split));
  return { ...next, filters };
}

function equals(property: string, key: string): AnalyticalFilter {
  return key === "(null)" ? { property_id: property, operator: "is_null" } : { property_id: property, operator: "eq", value: key };
}

export function bucketRange(key: string, grain: "day" | "week" | "month"): [string, string] {
  if (grain === "day") return [key, key];
  const iso = (value: number) => new Date(value).toISOString().slice(0, 10);
  if (grain === "month") {
    const [year, month] = key.split("-").map(Number);
    return [`${key}-01`, iso(Date.UTC(year, month, 0))];
  }
  const [year, week] = [Number(key.slice(0, 4)), Number(key.slice(6))];
  const fourth = new Date(Date.UTC(year, 0, 4));
  const monday = fourth.getTime() - ((fourth.getUTCDay() + 6) % 7) * 86_400_000 + (week - 1) * 7 * 86_400_000;
  return [iso(monday), iso(monday + 6 * 86_400_000)];
}
