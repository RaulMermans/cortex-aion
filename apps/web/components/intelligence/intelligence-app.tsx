"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import {
  createView,
  deleteView,
  drilldownMetric,
  duplicateView,
  exportAnalysis,
  fetchIntelligenceMetrics,
  fetchViews,
  formatIndicator,
  modeLabel,
  modeTone,
  patchView,
  queryMetric,
  sourceLine,
} from "@/lib/intelligence";
import { ApiError } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { BarChart, LineChart, ResultTable } from "@/components/intelligence/charts";
import { LiveGoldPanel } from "@/components/intelligence/live-gold-panel";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import type {
  AnalyticalQuery,
  AnalyticalResult,
  AnalyticalView,
  DrilldownResponse,
  PublishedMetric,
} from "@/lib/types";

type ChartType = AnalyticalView["chart_type"];

export function IntelligenceApp() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [metrics, setMetrics] = useState<PublishedMetric[]>([]);
  const [views, setViews] = useState<AnalyticalView[]>([]);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [groupBy, setGroupBy] = useState("");
  const [filterProperty, setFilterProperty] = useState("");
  const [filterOperator, setFilterOperator] = useState("eq");
  const [filterValue, setFilterValue] = useState("");
  const [dateProperty, setDateProperty] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [granularity, setGranularity] = useState("");
  const [chartType, setChartType] = useState<ChartType>("kpi");
  const [result, setResult] = useState<AnalyticalResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [viewName, setViewName] = useState("Saved analysis");
  const [drill, setDrill] = useState<DrilldownResponse | null>(null);
  const [provenanceOpen, setProvenanceOpen] = useState(false);
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";

  const load = useCallback(async () => {
    if (!workspace) return;
    const [metricPayload, viewPayload] = await Promise.all([
      fetchIntelligenceMetrics(workspace.id),
      fetchViews(workspace.id),
    ]);
    setMetrics(metricPayload.metrics);
    setViews(viewPayload.views);
    setSelectedId((current) => current ?? metricPayload.metrics[0]?.id ?? null);
  }, [workspace]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Intelligence unavailable."));
  }, [load]);

  const selected = useMemo(() => metrics.find((item) => item.id === selectedId) ?? null, [metrics, selectedId]);
  const visible = metrics.filter((item) => item.name.toLowerCase().includes(search.toLowerCase()));

  const queryBody = useCallback((): AnalyticalQuery | null => {
    if (!selected) return null;
    const filters =
      filterProperty && filterOperator
        ? [{ property_id: filterProperty, operator: filterOperator, value: filterValue || undefined }]
        : [];
    return {
      metric_id: selected.id,
      ontology_revision_id: selected.ontology_revision_id,
      group_by_property_ids: granularity ? [] : groupBy ? [groupBy] : [],
      filters,
      date_property_id: dateProperty || null,
      date_from: dateFrom || null,
      date_to: dateTo || null,
      time_granularity: granularity ? (granularity as "day" | "week" | "month") : null,
    };
  }, [selected, filterProperty, filterOperator, filterValue, groupBy, dateProperty, dateFrom, dateTo, granularity]);

  async function runAnalysis() {
    if (!workspace) return;
    const body = queryBody();
    if (!body) return;
    setError(null);
    setDrill(null);
    try {
      setResult(await queryMetric(workspace.id, body));
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Query failed.");
    }
  }

  useEffect(() => {
    if (selected) {
      void runAnalysis();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  function applyView(view: AnalyticalView) {
    setSelectedId(view.metric_id);
    setGroupBy(view.query.group_by_property_ids?.[0] ?? "");
    setFilterProperty(view.query.filters?.[0]?.property_id ?? "");
    setFilterOperator(view.query.filters?.[0]?.operator ?? "eq");
    setFilterValue(String(view.query.filters?.[0]?.value ?? ""));
    setDateProperty(view.query.date_property_id ?? "");
    setDateFrom(view.query.date_from ?? "");
    setDateTo(view.query.date_to ?? "");
    setGranularity(view.query.time_granularity ?? "");
    setChartType(view.chart_type);
    setViewName(view.name);
  }

  async function saveView(event: FormEvent) {
    event.preventDefault();
    if (!workspace || !selected) return;
    const body = queryBody();
    if (!body) return;
    await createView(workspace.id, {
      name: viewName,
      metric_id: selected.id,
      ontology_revision_id: selected.ontology_revision_id,
      query: body,
      chart_type: chartType,
    });
    await load();
  }

  async function inspectGroup(key: string) {
    if (!workspace) return;
    const body = queryBody();
    if (!body) return;
    setDrill(await drilldownMetric(workspace.id, { ...body, group_key: key, page: 1, page_size: 25 }));
  }

  async function download(format: "csv" | "json") {
    if (!workspace) return;
    const body = queryBody();
    if (!body) return;
    const { blob, filename } = await exportAnalysis(workspace.id, body, format);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  if (!workspace) return null;
  if (error && !metrics.length) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }

  const chartPoints = result?.series ?? [];
  const mode = result?.metric_id === selected?.id && result ? result.execution_mode : (selected?.execution_mode ?? "unavailable");
  const source = result ? sourceLine(result) : "";
  // Connected sources answer with totals only, so there are no records to open.
  const canInspect = Boolean(result && !result.provenance.connection_id);
  const inspectPoint = canInspect ? (point: { key: string }) => void inspectGroup(point.key) : undefined;
  const canChart = Boolean(chartPoints.length);

  return (
    <div className="grid gap-4 xl:grid-cols-[260px_minmax(0,1fr)_240px]">
      <AgentScreenSync
        module="intelligence"
        attachment={
          selected
            ? {
                resource_type: "metric",
                metric_id: selected.id,
                resource_id: selected.id,
                ontology_revision_id: selected.ontology_revision_id,
                label: selected.name,
              }
            : null
        }
      />
      <aside className="space-y-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Intelligence</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">Published metrics for {workspace.name}.</p>
        </div>
        <input
          aria-label="Search metrics"
          placeholder="Search metrics"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm"
        />
        <ul className="space-y-1">
          {visible.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => setSelectedId(item.id)}
                className={`w-full rounded-md px-2 py-1.5 text-left text-sm ${
                  item.id === selectedId ? "nav-active font-medium" : "text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]"
                }`}
              >
                <span className="block truncate">{item.name}</span>
                <span className="mt-0.5 block text-[11px] text-[var(--muted)]">
                  {item.aggregation} · {modeLabel(item.execution_mode)}
                </span>
              </button>
            </li>
          ))}
        </ul>
        {!visible.length ? <p className="text-sm text-[var(--muted)]">No published metrics.</p> : null}
      </aside>

      <section className="space-y-4">
        {workspace.slug === "retailsur" && workspace.role === "owner" ? <LiveGoldPanel key={workspace.id} workspaceId={workspace.id} workspaceSlug={workspace.slug} /> : null}
        {selected ? (
          <>
            <header className="border-b border-[var(--border)] pb-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 className="text-lg font-semibold">{selected.name}</h2>
                  <p className="mt-1 max-w-2xl text-sm text-[var(--muted)]">{selected.description}</p>
                </div>
                <Badge tone={modeTone(mode)}>{modeLabel(mode)}</Badge>
              </div>
              {selected.availability_reason ? (
                <p className="mt-2 text-sm text-[var(--muted)]">{selected.availability_reason}</p>
              ) : null}
            </header>

            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              <label className="text-xs">
                Group by
                <select
                  aria-label="Group by"
                  value={groupBy}
                  onChange={(event) => setGroupBy(event.target.value)}
                  disabled={Boolean(granularity)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                >
                  <option value="">None</option>
                  {selected.compatible_dimensions.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs">
                Filter property
                <select
                  aria-label="Filter property"
                  value={filterProperty}
                  onChange={(event) => setFilterProperty(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                >
                  <option value="">None</option>
                  {[...selected.compatible_dimensions, ...selected.compatible_date_properties].map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs">
                Operator
                <select
                  aria-label="Filter operator"
                  value={filterOperator}
                  onChange={(event) => setFilterOperator(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                >
                  <option value="eq">equals</option>
                  <option value="neq">not equals</option>
                  <option value="contains">contains</option>
                  <option value="gt">greater than</option>
                  <option value="gte">at least</option>
                  <option value="lt">less than</option>
                  <option value="lte">at most</option>
                </select>
              </label>
              <label className="text-xs">
                Filter value
                <input
                  aria-label="Filter value"
                  value={filterValue}
                  onChange={(event) => setFilterValue(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                />
              </label>
              <label className="text-xs">
                Date property
                <select
                  aria-label="Date property"
                  value={dateProperty}
                  onChange={(event) => setDateProperty(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                >
                  <option value="">None</option>
                  {selected.compatible_date_properties.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs">
                From
                <input
                  type="date"
                  aria-label="Date from"
                  value={dateFrom}
                  onChange={(event) => setDateFrom(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                />
              </label>
              <label className="text-xs">
                To
                <input
                  type="date"
                  aria-label="Date to"
                  value={dateTo}
                  onChange={(event) => setDateTo(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                />
              </label>
              <label className="text-xs">
                Time grouping
                <select
                  aria-label="Time grouping"
                  value={granularity}
                  onChange={(event) => setGranularity(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                >
                  <option value="">None</option>
                  <option value="day">Day</option>
                  <option value="week">ISO week</option>
                  <option value="month">Month</option>
                </select>
              </label>
              <label className="text-xs">
                Chart
                <select
                  aria-label="Chart type"
                  value={chartType}
                  onChange={(event) => setChartType(event.target.value as ChartType)}
                  className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                >
                  <option value="kpi">KPI</option>
                  <option value="bar">Bar</option>
                  <option value="bar_horizontal">Horizontal bar</option>
                  <option value="line">Line</option>
                  <option value="table">Table</option>
                </select>
              </label>
              <div className="flex items-end">
                <Button variant="primary" onClick={() => void runAnalysis()}>
                  Run analysis
                </Button>
              </div>
            </div>

            {error ? (
              <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
                {error}
              </p>
            ) : null}

            {result ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div>
                    <p className="text-[11px] tracking-wide text-[var(--muted)]">Result</p>
                    <p className="mt-1 text-2xl font-semibold tabular-nums">{formatIndicator(result)}</p>
                    <p className="mt-1 text-sm text-[var(--muted)]">
                      {result.matching_row_count} qualifying
                      {result.source_row_count == null ? " source rows" : ` of ${result.source_row_count} source rows`}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button onClick={() => setProvenanceOpen((open) => !open)}>Provenance</Button>
                    <Button onClick={() => void download("csv")}>Export CSV</Button>
                    <Button onClick={() => void download("json")}>Export JSON</Button>
                    {queryBody() ? (
                      <AttachToInvestigation
                        payload={{
                          kind: granularity ? "analytical_timeseries" : groupBy ? "analytical_grouped" : "analytical_metric",
                          query: queryBody() ?? undefined,
                          title: selected.name,
                        }}
                      />
                    ) : null}
                  </div>
                </div>
                {result.message ? <p className="text-sm text-[var(--muted)]">{result.message}</p> : null}
                {source ? (
                  <p className="text-xs break-words text-[var(--muted)]" data-testid="result-source">
                    {source}
                  </p>
                ) : null}
                {result.warnings.map((warning) => (
                  <p key={warning} className="text-xs text-[var(--muted)]">
                    {warning}
                  </p>
                ))}
                {provenanceOpen ? (
                  <dl className="grid gap-2 text-xs sm:grid-cols-2" data-testid="provenance-panel">
                    {Object.entries(result.provenance).map(([key, value]) => (
                      <div key={key}>
                        <dt className="uppercase tracking-wide text-[var(--muted)]">{key.replaceAll("_", " ")}</dt>
                        <dd className="break-all">{value ?? "—"}</dd>
                      </div>
                    ))}
                  </dl>
                ) : null}
                {chartType === "bar" && canChart ? (
                  <BarChart points={chartPoints} onSelect={inspectPoint} />
                ) : null}
                {chartType === "bar_horizontal" && canChart ? (
                  <BarChart points={chartPoints} horizontal onSelect={inspectPoint} />
                ) : null}
                {chartType === "line" && canChart ? <LineChart points={chartPoints} /> : null}
                {(chartType === "table" || (canChart && chartType === "kpi")) && canChart ? (
                  <ResultTable points={chartPoints} onSelect={inspectPoint} />
                ) : null}
                {canInspect && (result.status === "ok" || result.status === "empty") ? (
                  <Button onClick={() => void inspectGroup(canChart ? chartPoints[0].key : "")}>
                    Inspect supporting records
                  </Button>
                ) : null}
              </div>
            ) : null}

            {drill ? (
              <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
                <h3 className="text-sm font-semibold">Supporting records</h3>
                <p className="mt-1 text-sm text-[var(--muted)]">
                  {drill.matching_row_count ?? drill.total_rows} qualifying source rows. Row count is not necessarily the
                  metric result.
                </p>
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
                        {drill.columns.map((column) => (
                          <th key={column} className="px-2 py-1">
                            {column}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {drill.rows.map((row, index) => (
                        <tr key={index} className="border-t border-[var(--border)]">
                          {drill.columns.map((column) => (
                            <td key={column} className="px-2 py-1">
                              {row[column] == null ? "—" : String(row[column])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : null}
          </>
        ) : (
          <p className="text-sm text-[var(--muted)]">Select a published metric to explore.</p>
        )}
      </section>

      <aside className="space-y-3">
        <h2 className="text-sm font-semibold">Saved views</h2>
        {canEdit && selected ? (
          <form onSubmit={(event) => void saveView(event)} className="space-y-2 rounded-lg border border-[var(--border)] p-3">
            <label className="text-xs">
              Name
              <input
                aria-label="View name"
                value={viewName}
                onChange={(event) => setViewName(event.target.value)}
                className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
              />
            </label>
            <Button type="submit" variant="primary">
              Save analytical view
            </Button>
          </form>
        ) : null}
        <ul className="space-y-2">
          {views.map((view) => (
            <li key={view.id} className="rounded-md border border-[var(--border)] bg-[var(--surface)] p-3 text-sm">
              <button type="button" className="text-left font-medium hover:underline" onClick={() => applyView(view)}>
                {view.name}
              </button>
              {!view.uses_current_revision ? (
                <p className="mt-1 text-xs text-[var(--warn)]">Uses an earlier ontology revision.</p>
              ) : null}
              {canEdit ? (
                <div className="mt-2 flex flex-wrap gap-1">
                  {!view.uses_current_revision ? (
                    <Button onClick={() => void patchView(workspace.id, view.id, { adopt_current_revision: true }).then(load)}>
                      Adopt current revision
                    </Button>
                  ) : null}
                  <Button onClick={() => void duplicateView(workspace.id, view.id).then(load)}>Duplicate</Button>
                  <Button onClick={() => void deleteView(workspace.id, view.id).then(load)}>Remove</Button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      </aside>
    </div>
  );
}
