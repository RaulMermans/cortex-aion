"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChartView, Delta, Histogram, RankedBars, ResultTable, Scatter, type PointRef } from "@/components/intelligence/charts";
import { LiveGoldPanel } from "@/components/intelligence/live-gold-panel";
import { ObservationActions, type Observation } from "@/components/intelligence/observation-actions";
import { ReportStudio } from "@/components/intelligence/report-studio";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { SelectField } from "@/components/ui/field";
import { AgentScreenSync } from "@/lib/agent-screen";
import { ApiError } from "@/lib/api";
import { CHART_NAME, chartChoices, OTHER } from "@/lib/chart-data";
import {
  analyzeMetric,
  createView,
  deleteView,
  drilldownMetric,
  duplicateView,
  exportAnalysis,
  fetchIntelligenceMetrics,
  fetchViews,
  formatChange,
  formatHeadline,
  formatIndicator,
  formatKey,
  formatPercent,
  formatRange,
  formatTime,
  modeLabel,
  modeTone,
  patchView,
  relateMetrics,
  sourceLine,
} from "@/lib/intelligence";
import { workspaceHref } from "@/lib/modules";
import { download } from "@/lib/report";
import { atPoint, COMPARISONS, fromQuery, PERIODS, readStudio, toRequest, writeStudio, type StudioState } from "@/lib/studio";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { cn } from "@/lib/utils";
import type {
  AnalysisResponse,
  AnalyticalView,
  DrilldownResponse,
  PublishedMetric,
  RelationshipResponse,
  WorkspaceDetail,
} from "@/lib/types";

const ADDITIVE = new Set(["sum", "count"]);
const TABS = [
  ["findings", "Findings"],
  ["statistics", "Statistics"],
  ["drivers", "Contributing groups"],
  ["relationship", "Relationship"],
  ["records", "Records"],
  ["source", "Source"],
] as const;
type Tab = (typeof TABS)[number][0];

export function IntelligenceApp({ route = "intelligence" }: { route?: string }) {
  const { state } = useWorkspaceContext();
  if (state.kind !== "ready") return null;
  if (route.endsWith("/report")) return <ReportStudio workspace={state.workspace} />;
  return (
    <Suspense>
      <Studio key={state.workspace.id} workspace={state.workspace} />
    </Suspense>
  );
}

/** Calculable metrics first, then dated ones, then those with most data. */
const isMoney = (metric: PublishedMetric) => Boolean(metric.currency_property_id) || /^[A-Z]{3}$/.test(metric.unit ?? "");

function firstUse(metric: PublishedMetric) {
  return (metric.executable ? 2e9 : 0) + (metric.compatible_date_properties.length ? 1e9 : 0) + (metric.source_rows ?? 0) + (metric.aggregation !== "sum" ? 0 : isMoney(metric) ? 0.5 : 0.25);
}

/** A useful first look: the last months against the months before, or the first category for undated metrics. */
function firstLook(metric: PublishedMetric): StudioState {
  const date = metric.compatible_date_properties[0]?.id ?? null;
  const category = metric.compatible_dimensions.find((item) => item.semantic_type === "category")?.id ?? null;
  const base = { metric: metric.id, from: null, to: null, split: null, filters: [], chart: null };
  return date
    ? { ...base, period: "91d", compare: "previous_period", dateProperty: date, grain: "day", group: null }
    : { ...base, period: null, compare: "none", dateProperty: null, grain: null, group: category };
}

function Studio({ workspace }: { workspace: WorkspaceDetail }) {
  const params = useSearchParams();
  const [metrics, setMetrics] = useState<PublishedMetric[] | null>(null);
  const [views, setViews] = useState<AnalyticalView[]>([]);
  const [search, setSearch] = useState("");
  const [setup, setSetup] = useState<StudioState | null>(null);
  const [revision, setRevision] = useState<string | null>(null);
  const [found, setFound] = useState<AnalysisResponse | null>(null);
  const [population, setPopulation] = useState<"series" | "records">("series");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<PointRef | null>(null);
  const [tab, setTab] = useState<Tab>("findings");
  const latest = useRef(0);
  const canEdit = workspace.role === "owner" || workspace.role === "editor";

  const load = useCallback(async () => {
    const [metricPayload, viewPayload] = await Promise.all([fetchIntelligenceMetrics(workspace.id), fetchViews(workspace.id)]);
    setMetrics(metricPayload.metrics);
    setViews(viewPayload.views);
    return { metrics: metricPayload.metrics, views: viewPayload.views };
  }, [workspace.id]);

  const address = params.toString();
  const written = useRef<string | null>(null);
  useEffect(() => {
    // Ignore the address changes this page makes itself. Links and Back arrive here.
    if (written.current === address) return;
    load()
      .then(({ metrics: list, views: saved }) => {
        const query = new URLSearchParams(address);
        const view = saved.find((item) => item.id === query.get("view"));
        const wanted = view ? fromQuery(view.query, view.chart_type) : readStudio(query);
        const metric = list.find((item) => item.id === wanted.metric);
        const start = [...list].sort((a, b) => firstUse(b) - firstUse(a))[0];
        setRevision(view && !view.uses_current_revision ? view.ontology_revision_id : null);
        setSetup(view || (metric && query.size > 1) ? wanted : metric || start ? firstLook(metric ?? start) : null);
        setSelected(null);
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Intelligence unavailable."));
  }, [address, load]);

  const metric = useMemo(() => metrics?.find((item) => item.id === setup?.metric) ?? null, [metrics, setup?.metric]);
  // Reading a connected source costs money, so it only happens when a person asks.
  const manual = metric?.execution_mode === "live";
  const request = useMemo(
    () => (setup && (metric || revision) ? { ...toRequest(setup, revision ?? metric?.ontology_revision_id ?? null), population } : null),
    [setup, metric, revision, population],
  );

  const run = useCallback(
    async (refresh = false) => {
      if (!request) return;
      const ticket = ++latest.current;
      setBusy(true);
      setError(null);
      try {
        const next = await analyzeMetric(workspace.id, request, refresh);
        if (ticket === latest.current) setFound(next);
      } catch (err: unknown) {
        if (ticket !== latest.current) return;
        setFound(null);
        setError(err instanceof ApiError ? err.message : "The analysis could not be calculated.");
      } finally {
        if (ticket === latest.current) setBusy(false);
      }
    },
    [request, workspace.id],
  );

  useEffect(() => {
    if (!setup) return;
    const next = writeStudio(setup);
    if (next !== written.current) {
      written.current = next;
      window.history.replaceState(null, "", `${window.location.pathname}?${next}`);
    }
  }, [setup]);
  useEffect(() => {
    if (!request) return;
    if (manual) {
      latest.current += 1;
      setBusy(false);
      setFound(null);
      return;
    }
    const handle = window.setTimeout(() => void run(), 150);
    return () => window.clearTimeout(handle);
  }, [request, manual, run]);

  const change = (next: Partial<StudioState>) => {
    setSelected(null);
    setSetup((current) => (current ? { ...current, ...next } : current));
  };

  const choose = (next: PublishedMetric) => {
    setRevision(null);
    setSelected(null);
    setPopulation("series");
    setSetup(firstLook(next));
  };

  if (error && !metrics) return <Alert>{error}</Alert>;
  if (!metrics) return <p role="status" className="text-sm text-[var(--muted)]">Loading published metrics…</p>;

  const visible = metrics.filter((item) => item.name.toLowerCase().includes(search.toLowerCase()));
  const groups = Array.from(new Set(visible.map((item) => item.entity_name ?? "Other")));
  const result = found?.result ?? null;
  const current = result && result.metric_id === setup?.metric ? result : null;
  const mode = current?.execution_mode ?? metric?.execution_mode ?? "unavailable";
  const choices = setup ? chartChoices(setup.grain, Boolean(setup.group), Boolean(setup.split), ADDITIVE.has(metric?.aggregation ?? "")) : [];
  const chart = setup?.chart && choices.includes(setup.chart) ? setup.chart : choices[0];
  const point = selected && current?.series.find((item) => item.key === selected.key && (item.split ?? null) === (selected.split ?? null));
  const range = formatRange(found?.period.date_from, found?.period.date_to);
  const local = Boolean(current && !current.provenance.connection_id);

  const observation: Observation | null =
    current && found && metric && current.status === "ok"
      ? point && selected
        ? {
            title: `${metric.name}, ${[selected.split, formatKey(selected.key, true)].filter(Boolean).join(", ")}`,
            query: atPoint(found.query, selected.key, selected.split),
            compare: setup?.grain ? "none" : setup?.compare,
            within: { query: found.query, compare: setup?.compare, key: selected.key, split: selected.split },
          }
        : { title: `${metric.name}, ${range}`, query: found.query, compare: setup?.compare, chart }
      : null;

  return (
    <div className="grid gap-x-6 gap-y-5 xl:grid-cols-[236px_minmax(0,1fr)]">
      <AgentScreenSync
        module="intelligence"
        attachment={
          metric && setup
            ? {
                resource_type: found && current ? "analytical_query" : "metric",
                metric_id: metric.id,
                resource_id: metric.id,
                ontology_revision_id: metric.ontology_revision_id,
                label: metric.name,
                ...(found && current ? { query: found.query, compare: setup.compare } : {}),
              }
            : null
        }
      />
      <aside className="space-y-4">
        <div className="flex items-baseline justify-between gap-2">
          <h1 className="text-lg font-semibold tracking-tight">Intelligence</h1>
          <Link href={workspaceHref(workspace.slug, "intelligence/report")} className="text-[13px] text-[var(--accent)] hover:underline">
            Executive report
          </Link>
        </div>
        <SelectField
          label="Metric"
          className="w-full xl:hidden"
          value={setup?.metric ?? ""}
          onChange={(event) => {
            const next = metrics.find((item) => item.id === event.target.value);
            if (next) choose(next);
          }}
        >
          {metrics.map((item) => (
            <option key={item.id} value={item.id}>{item.executable ? item.name : `${item.name} (${modeLabel(item.execution_mode).toLowerCase()})`}</option>
          ))}
        </SelectField>
        <input
          aria-label="Search metrics"
          placeholder="Search metrics"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="hidden h-8 w-full rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-2 text-[13px] xl:block"
        />
        <div className="hidden space-y-3 xl:block">
          {groups.map((name) => (
            <div key={name}>
              <h2 className="px-2 text-xs text-[var(--muted)]">{name}</h2>
              <ul>
                {visible
                  .filter((item) => (item.entity_name ?? "Other") === name)
                  .map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        aria-current={item.id === setup?.metric ? "true" : undefined}
                        onClick={() => choose(item)}
                        className={cn(
                          "w-full rounded-md px-2 py-1.5 text-left text-[13px] leading-snug",
                          item.id === setup?.metric ? "nav-active font-medium" : "text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]",
                        )}
                      >
                        {item.name}
                        {item.executable ? null : <span className="block text-xs font-normal text-[var(--muted)]">{modeLabel(item.execution_mode)}</span>}
                      </button>
                    </li>
                  ))}
              </ul>
            </div>
          ))}
          {!visible.length ? <p className="text-sm text-[var(--muted)]">No published metrics.</p> : null}
        </div>
        <SavedViews
          workspaceId={workspace.id}
          views={views}
          canEdit={canEdit}
          onOpen={(view) => {
            setSelected(null);
            setRevision(view.uses_current_revision ? null : view.ontology_revision_id);
            setSetup(fromQuery(view.query, view.chart_type));
          }}
          onChanged={load}
        />
      </aside>

      <div className="min-w-0 space-y-4">
        {workspace.slug === "retailsur" && workspace.role === "owner" ? <LiveGoldPanel workspaceId={workspace.id} workspaceSlug={workspace.slug} /> : null}
        {setup && metric ? (
          <>
            <header className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="flex flex-wrap items-center gap-2 text-lg font-semibold tracking-tight">
                  {metric.name}
                  <Badge tone={modeTone(mode)}>{modeLabel(mode)}</Badge>
                </h2>
                <p className="mt-1 max-w-prose text-sm text-[var(--muted)]">{metric.description}</p>
                {metric.availability_reason && !current ? <p className="mt-1 max-w-prose text-sm text-[var(--muted)]">{metric.availability_reason}</p> : null}
                {revision ? <p className="mt-1 text-sm text-[var(--warn)]">This saved view uses an earlier ontology revision.</p> : null}
              </div>
              {canEdit && (metric.executable || revision) ? <SaveView workspaceId={workspace.id} metric={metric} request={found?.query ?? null} chart={chart} onSaved={load} /> : null}
            </header>

            {metric.executable || revision ? <Toolbar metric={metric} setup={setup} change={change} choices={choices} chart={chart} manual={manual} busy={busy} onRun={() => void run(true)} /> : null}
            {error ? <Alert>{error}</Alert> : null}

            <section className={cn("panel min-w-0 p-4 transition-opacity", busy && "opacity-60")} aria-busy={busy} aria-label="Result">
              {current && found ? (
                <>
                  <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
                    <div>
                      <p className="text-xs text-[var(--muted)]">{range}</p>
                      <p className="mt-0.5 text-3xl font-semibold tracking-tight tabular-nums">
                        {current.status === "ok" ? formatHeadline(current.value, current.unit, current.currency) : formatIndicator(current)}
                      </p>
                      {found.comparison.status === "ok" ? (
                        <p className="mt-1 text-sm text-[var(--muted)]">
                          <Delta comparison={found.comparison} unit={current.unit} className="text-[var(--text)]" /> from{" "}
                          {formatHeadline(found.comparison.previous_value, current.unit, current.currency)} in {formatRange(found.comparison.date_from, found.comparison.date_to)}
                        </p>
                      ) : found.comparison.status === "not_comparable" ? (
                        <p className="mt-1 text-sm text-[var(--muted)]">No comparison. {found.comparison.reason}</p>
                      ) : null}
                    </div>
                    <div className={cn("flex gap-2", current.status !== "ok" && "hidden")}>
                      {(["csv", "json"] as const).map((format) => (
                        <Button
                          key={format}
                          onClick={() =>
                            void exportAnalysis(workspace.id, found.query, format)
                              .then(({ blob, filename }) => download(blob, filename))
                              .catch(() => setError("The export failed."))
                          }
                        >
                          Export {format.toUpperCase()}
                        </Button>
                      ))}
                    </div>
                  </div>
                  {current.message && current.status !== "ok" ? <p className="text-sm text-[var(--muted)]">{current.message}</p> : null}
                  {current.status === "ok" && chart ? (
                    <ChartView
                      type={chart}
                      label={`${metric.name}${setup.grain ? ` per ${setup.grain}` : ""}`}
                      points={current.series}
                      grain={setup.grain}
                      previous={found.previous?.series}
                      average={chart === "line" && !setup.split ? found.statistics.moving_average : []}
                      averageLabel={found.statistics.moving_window ? `Average of ${found.statistics.moving_window} ${setup.grain}s` : undefined}
                      anomalies={chart === "line" ? (found.statistics.anomalies ?? []) : []}
                      partial={found.statistics.excluded_partial}
                      drivers={null}
                      selected={selected}
                      onSelect={(next) => next.split !== OTHER && setSelected(next)}
                      onZoom={setup.grain === "day" ? (from, to) => change({ period: "custom", from, to }) : undefined}
                      height={320}
                      unit={current.unit}
                      currency={current.currency}
                    />
                  ) : null}
                  {setup.grain === "day" && chart !== "table" && chart !== "heatmap" ? (
                    <p className="mt-1 text-xs text-[var(--muted)]">Drag across the chart to zoom in. Select a point to act on it.</p>
                  ) : null}
                  {observation ? (
                    <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-[var(--border)] pt-3">
                      <p className="min-w-0 text-sm" aria-live="polite">
                        {point ? (
                          <>
                            <span className="font-medium">{[selected?.split, formatKey(point.key, true)].filter(Boolean).join(", ")}</span>{" "}
                            <span className="tabular-nums">{formatHeadline(point.value, current.unit, current.currency)}</span>{" "}
                            <button type="button" className="text-xs text-[var(--muted)] hover:underline" onClick={() => setSelected(null)}>
                              Clear
                            </button>
                          </>
                        ) : (
                          <span className="text-[var(--muted)]">This whole result</span>
                        )}
                      </p>
                      <ObservationActions observation={observation} openInStudio={false} />
                      {point && selected ? (
                        <Button
                          onClick={() => {
                            const focus = atPoint(found.query, selected.key, selected.split);
                            const next = fromQuery(focus, null, setup.compare);
                            const date = setup.dateProperty;
                            change({ ...next, dateProperty: date, grain: date && (!setup.grain || setup.grain !== "day") ? "day" : null });
                          }}
                        >
                          Focus on this
                        </Button>
                      ) : null}
                    </div>
                  ) : null}
                  {sourceLine(current) ? (
                    <p className="mt-3 text-xs break-words text-[var(--muted)]" data-testid="result-source">
                      {sourceLine(current)}
                    </p>
                  ) : null}
                  {current.warnings.length ? (
                    <ul className="mt-2 space-y-0.5 text-xs text-[var(--muted)]">
                      {current.warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  ) : null}
                </>
              ) : manual && !busy ? (
                <p className="py-10 text-center text-sm text-[var(--muted)]">This metric reads a connected source. Press Run analysis when the selection is ready.</p>
              ) : (
                <div className="h-72 motion-safe:animate-pulse" role="status">
                  <span className="sr-only">{busy ? "Calculating" : "No result"}</span>
                </div>
              )}
            </section>

            {found && current?.status === "ok" ? (
              <Details
                key={metric.id}
                workspace={workspace}
                metric={metric}
                metrics={metrics}
                setup={setup}
                found={found}
                local={local}
                tab={tab}
                setTab={setTab}
                selected={selected}
                population={population}
                setPopulation={setPopulation}
              />
            ) : null}
          </>
        ) : metrics.length ? (
          <p className="text-sm text-[var(--muted)]">This metric is not in the published ontology. Choose another one.</p>
        ) : (
          <p className="text-sm text-[var(--muted)]">
            Publish an ontology with metrics to start.{" "}
            <Link href={workspaceHref(workspace.slug, "data/ontology")} className="text-[var(--accent)] hover:underline">
              Open Ontology
            </Link>
          </p>
        )}
      </div>
    </div>
  );
}

function Toolbar({
  metric,
  setup,
  change,
  choices,
  chart,
  manual,
  busy,
  onRun,
}: {
  metric: PublishedMetric;
  setup: StudioState;
  change: (next: Partial<StudioState>) => void;
  choices: ReturnType<typeof chartChoices>;
  chart: StudioState["chart"] | undefined;
  manual: boolean;
  busy: boolean;
  onRun: () => void;
}) {
  const dates = metric.compatible_date_properties;
  const filter = setup.filters[0];
  const [property, setProperty] = useState(filter?.property_id ?? "");
  const [operator, setOperator] = useState(filter?.operator ?? "eq");
  const [value, setValue] = useState(String(filter?.value ?? ""));
  const [open, setOpen] = useState(false);
  const dimensions = metric.compatible_dimensions;
  const nameOf = (id: string) => [...dimensions, ...dates].find((item) => item.id === id)?.name ?? "Property";
  const field = "mt-1 block h-8 w-full rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-2 text-[13px] text-[var(--text)]";
  const compared = setup.period && setup.period !== "all";

  function addFilter(event: FormEvent) {
    event.preventDefault();
    if (!property) return;
    const noValue = operator === "is_null" || operator === "is_not_null";
    const next = { property_id: property, operator, value: noValue ? undefined : value };
    change({ filters: [...setup.filters.filter((item) => item.property_id !== property || item.operator !== operator), next].slice(0, 8) });
  }

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(7rem,1fr))] items-end gap-2">
        <SelectField label="Period" value={setup.period ?? ""} disabled={!dates.length} onChange={(event) => {
          const period = event.target.value as StudioState["period"];
          change({ period, dateProperty: setup.dateProperty ?? dates[0]?.id ?? null, ...(period === "custom" ? {} : { from: null, to: null }) });
          if (period === "custom") setOpen(true);
        }}>
          {setup.period ? null : <option value="">No date</option>}
          {PERIODS.map(([id, name]) => (
            <option key={id} value={id}>{name}</option>
          ))}
          <option value="custom">Chosen dates</option>
        </SelectField>
        <SelectField label="Compare with" value={compared ? setup.compare : "none"} disabled={!compared} onChange={(event) => change({ compare: event.target.value as StudioState["compare"] })}>
          {COMPARISONS.map(([id, name]) => (
            <option key={id} value={id}>{name}</option>
          ))}
        </SelectField>
        <SelectField
          label="Group by"
          value={setup.grain ?? setup.group ?? ""}
          onChange={(event) => {
            const next = event.target.value;
            const grain = next === "day" || next === "week" || next === "month" ? next : null;
            change({ grain, group: grain ? null : next || null, split: setup.split === next || !next ? null : setup.split, dateProperty: setup.dateProperty ?? (grain ? dates[0]?.id : null) ?? null });
          }}
        >
          <option value="">Nothing</option>
          {dates.length ? (
            <optgroup label="Time">
              <option value="day">Day</option>
              <option value="week">Week</option>
              <option value="month">Month</option>
            </optgroup>
          ) : null}
          {dimensions.length ? (
            <optgroup label="Category">
              {dimensions.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </optgroup>
          ) : null}
        </SelectField>
        <SelectField label="Split by" value={setup.split ?? ""} disabled={!setup.grain && !setup.group} onChange={(event) => change({ split: event.target.value || null })}>
          <option value="">Nothing</option>
          {dimensions.filter((item) => item.id !== setup.group).map((item) => (
            <option key={item.id} value={item.id}>{item.name}</option>
          ))}
        </SelectField>
        <SelectField label="Chart type" value={chart ?? ""} onChange={(event) => change({ chart: event.target.value as StudioState["chart"] })}>
          {choices.map((item) => (
            <option key={item} value={item}>{CHART_NAME[item]}</option>
          ))}
        </SelectField>
        <div className={cn("flex gap-2", manual && "col-span-2")}>
          <Button className="h-8 flex-1 whitespace-nowrap" aria-expanded={open} onClick={() => setOpen(!open)}>
            Filters{setup.filters.length ? ` (${setup.filters.length})` : ""}
          </Button>
          {manual ? (
            <Button variant="primary" className="h-8 whitespace-nowrap" disabled={busy} onClick={onRun}>
              {busy ? "Reading…" : "Run analysis"}
            </Button>
          ) : null}
        </div>
      </div>
      {setup.filters.length || setup.period === "custom" ? (
        <ul className="flex flex-wrap gap-2 text-xs">
          {setup.period === "custom" ? (
            <li className="rounded-[var(--radius)] bg-[var(--surface-2)] px-2 py-1">{formatRange(setup.from, setup.to)}</li>
          ) : null}
          {setup.filters.map((item, index) => (
            <li key={`${item.property_id}${item.operator}`} className="flex items-center gap-2 rounded-[var(--radius)] bg-[var(--surface-2)] px-2 py-1">
              {nameOf(item.property_id)} {OPERATOR_NAME[item.operator] ?? item.operator} {item.value == null ? "" : String(item.value)}
              <button type="button" className="min-h-5 text-[var(--muted)] hover:text-[var(--text)]" aria-label={`Remove filter on ${nameOf(item.property_id)}`} onClick={() => change({ filters: setup.filters.filter((_, at) => at !== index) })}>
                ✕
              </button>
            </li>
          ))}
          <li>
            <button type="button" className="min-h-6 text-[var(--muted)] hover:text-[var(--text)] hover:underline" onClick={() => change({ filters: [], ...(setup.period === "custom" ? { period: "91d", from: null, to: null } : {}) })}>
              Reset filters
            </button>
          </li>
        </ul>
      ) : null}
      {open ? (
        <div className="panel grid gap-4 p-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
          <fieldset className="grid grid-cols-2 gap-2 text-xs text-[var(--muted)]" disabled={!dates.length}>
            <legend className="sr-only">Dates</legend>
            <label>
              From
              <input type="date" aria-label="Date from" value={setup.from ?? ""} className={field} onChange={(event) => change({ period: "custom", from: event.target.value || null, dateProperty: setup.dateProperty ?? dates[0]?.id ?? null })} />
            </label>
            <label>
              To
              <input type="date" aria-label="Date to" value={setup.to ?? ""} className={field} onChange={(event) => change({ period: "custom", to: event.target.value || null, dateProperty: setup.dateProperty ?? dates[0]?.id ?? null })} />
            </label>
            {dates.length > 1 ? (
              <SelectField label="Date property" className="col-span-2" value={setup.dateProperty ?? ""} onChange={(event) => change({ dateProperty: event.target.value })}>
                {dates.map((item) => (
                  <option key={item.id} value={item.id}>{item.name}</option>
                ))}
              </SelectField>
            ) : null}
          </fieldset>
          <form onSubmit={addFilter} className="grid grid-cols-2 items-end gap-2 sm:grid-cols-[1fr_1fr_1fr_auto]">
            <SelectField label="Filter property" value={property} onChange={(event) => setProperty(event.target.value)}>
              <option value="">Choose</option>
              {[...dimensions, ...dates].map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </SelectField>
            <SelectField label="Filter operator" value={operator} onChange={(event) => setOperator(event.target.value)}>
              {Object.entries(OPERATOR_NAME).map(([id, name]) => (
                <option key={id} value={id}>{name}</option>
              ))}
            </SelectField>
            <label className="text-xs text-[var(--muted)]">
              Filter value
              <input aria-label="Filter value" value={value} disabled={operator.startsWith("is_")} onChange={(event) => setValue(event.target.value)} className={field} />
            </label>
            <Button type="submit" className="h-8" disabled={!property}>Add filter</Button>
          </form>
        </div>
      ) : null}
    </div>
  );
}

const OPERATOR_NAME: Record<string, string> = {
  eq: "is",
  neq: "is not",
  contains: "contains",
  gt: "more than",
  gte: "at least",
  lt: "less than",
  lte: "at most",
  is_null: "is empty",
  is_not_null: "is not empty",
};

function Details(props: {
  workspace: WorkspaceDetail;
  metric: PublishedMetric;
  metrics: PublishedMetric[];
  setup: StudioState;
  found: AnalysisResponse;
  local: boolean;
  tab: Tab;
  setTab: (tab: Tab) => void;
  selected: PointRef | null;
  population: "series" | "records";
  setPopulation: (value: "series" | "records") => void;
}) {
  const { tab, setTab, found, local } = props;
  const tabs = TABS.filter(([id]) => (id === "records" ? local : id === "drivers" ? props.metric.compatible_dimensions.length > 0 : true));
  const shown = tabs.some(([id]) => id === tab) ? tab : "findings";
  return (
    <section>
      <div role="tablist" aria-label="Analysis details" className="flex gap-1 overflow-x-auto border-b border-[var(--border)]">
        {tabs.map(([id, name], index) => (
          <button
            key={id}
            id={`tab-${id}`}
            type="button"
            role="tab"
            aria-selected={shown === id}
            aria-controls="analysis-details"
            tabIndex={shown === id ? 0 : -1}
            onClick={() => setTab(id)}
            onKeyDown={(event) => {
              const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
              if (!step) return;
              const next = tabs[(index + step + tabs.length) % tabs.length][0];
              setTab(next);
              document.getElementById(`tab-${next}`)?.focus();
            }}
            className={cn("shrink-0 border-b-2 px-3 py-2 text-[13px]", shown === id ? "border-[var(--accent)] font-medium" : "border-transparent text-[var(--muted)] hover:text-[var(--text)]")}
          >
            {name}
            {id === "findings" && found.insights.length ? ` (${found.insights.length})` : ""}
          </button>
        ))}
      </div>
      <div id="analysis-details" role="tabpanel" aria-labelledby={`tab-${shown}`} className="pt-4">
        {shown === "findings" ? <FindingsTab {...props} /> : null}
        {shown === "statistics" ? <StatisticsTab {...props} /> : null}
        {shown === "drivers" ? <DriversTab {...props} /> : null}
        {shown === "relationship" ? <RelationshipTab {...props} /> : null}
        {shown === "records" ? <RecordsTab {...props} /> : null}
        {shown === "source" ? <SourceTab {...props} /> : null}
      </div>
    </section>
  );
}
type DetailProps = Parameters<typeof Details>[0];

function FindingsTab({ found, setup }: DetailProps) {
  if (!found.insights.length) return <p className="text-sm text-[var(--muted)]">Nothing in this result passed the reporting rules. Smaller changes are treated as normal variation.</p>;
  return (
    <ul className="divide-y divide-[var(--border)]">
      {found.insights.map((item) => (
        <li key={item.id} className="space-y-2 py-3 first:pt-0">
          <p className="flex flex-wrap justify-between gap-x-4 text-sm">
            <span className="font-medium">{item.title}</span>
            <span className="tabular-nums">{item.observed}</span>
          </p>
          <p className="max-w-prose text-xs text-[var(--muted)]">
            {item.basis} {item.method} {item.limitations.join(" ")}
          </p>
          <ObservationActions
            openInStudio={false}
            observation={{ title: item.title, query: item.query, compare: item.type === "period_change" ? setup.compare : "none", prompt: `${item.title}. What does the evidence show, what could explain it, and what should we check first?` }}
          />
        </li>
      ))}
    </ul>
  );
}

const MEASURES: [string, string][] = [
  ["count", "Values"],
  ["mean", "Mean"],
  ["median", "Median"],
  ["standard_deviation", "Standard deviation"],
  ["min", "Minimum"],
  ["q1", "Lower quartile"],
  ["q3", "Upper quartile"],
  ["p10", "10th percentile"],
  ["p90", "90th percentile"],
  ["max", "Maximum"],
];

function StatisticsTab({ found, metric, setup, local, population, setPopulation }: DetailProps) {
  const block = found.statistics;
  const units = { unit: found.result.unit, currency: found.result.currency };
  const summary = block.summary ?? {};
  const counted = metric.aggregation === "count" || metric.aggregation === "count_distinct";
  return (
    <div className="space-y-4">
      {local && !counted ? (
        <SelectField label="Describe" className="w-56" value={population} onChange={(event) => setPopulation(event.target.value as "series" | "records")}>
          <option value="series">Values in the chart</option>
          <option value="records">Individual records</option>
        </SelectField>
      ) : null}
      {block.status !== "ok" ? (
        <p className="text-sm text-[var(--muted)]">{block.message}</p>
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <h3 className="mb-2 text-sm font-medium">Summary of {block.population}</h3>
              <dl className="grid grid-cols-2 gap-x-6 text-sm">
                {MEASURES.filter(([key]) => summary[key] != null).map(([key, name]) => (
                  <div key={key} className="flex justify-between gap-3 border-b border-[var(--border)] py-1.5">
                    <dt className="text-[var(--muted)]">{name}</dt>
                    <dd className="tabular-nums">{key === "count" ? summary[key] : formatHeadline(summary[key] as number, units.unit, units.currency)}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <div className="min-w-0">
              <h3 className="mb-2 text-sm font-medium">Distribution</h3>
              <Histogram bins={block.histogram} median={summary.median} {...units} />
              <p className="mt-1 text-xs text-[var(--muted)]">Number of values in each range. The dashed line is the median.</p>
            </div>
          </div>
          {setup.grain && population === "series" ? (
            <div className="space-y-1 text-sm">
              <h3 className="font-medium">Over time</h3>
              {block.trend ? <p>{trendText(block.trend, units)}</p> : <p className="text-[var(--muted)]">There are too few values for a trend.</p>}
              <p>
                {block.anomaly_note ?? (block.anomalies?.length ? `Unusual: ${block.anomalies.slice(0, 6).map((item) => [item.split, formatKey(item.key, true)].filter(Boolean).join(" ")).join("; ")}${block.anomalies.length > 6 ? ` and ${block.anomalies.length - 6} more` : ""}.` : "No unusual value was found.")}
              </p>
              {block.excluded_partial.length ? <p className="text-[var(--muted)]">Left out because they are incomplete: {block.excluded_partial.slice(0, 8).map((key) => formatKey(key, true)).join(", ")}{block.excluded_partial.length > 8 ? ` and ${block.excluded_partial.length - 8} more` : ""}.</p> : null}
            </div>
          ) : null}
          <p className="max-w-prose text-xs text-[var(--muted)]">
            Standard deviation treats the values as a sample. Missing values are left out, not counted as zero. Unusual means far from this metric&apos;s own recent pattern. It does not mean wrong.
          </p>
        </>
      )}
    </div>
  );
}

function trendText(trend: Record<string, number | string | null>, units: { unit: string | null; currency: string | null }) {
  if (trend.direction === "no clear direction") return "No clear upward or downward direction.";
  const change = Number(trend.change_over_range);
  return `A straight line through the values is ${trend.direction}: ${units.unit === "%" ? formatChange(change, "%") : `${change > 0 ? "+" : "−"}${formatHeadline(Math.abs(change), units.unit, units.currency)}`} from the start to the end (${formatPercent(Number(trend.relative_change))} of the mean).`;
}

function DriversTab({ workspace, metric, setup, found }: DetailProps) {
  const options = metric.compatible_dimensions;
  const [property, setProperty] = useState((options.find((item) => item.semantic_type === "category") ?? options[0]).id);
  const [answer, setAnswer] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const live = found.result.execution_mode === "live";
  const key = JSON.stringify([found.query, setup.compare, property]);

  const run = useCallback(async () => {
    const [query, compare, drivers] = JSON.parse(key);
    setBusy(true);
    setError(null);
    try {
      setAnswer(await analyzeMetric(workspace.id, { ...query, time_granularity: null, group_by_property_ids: [drivers], split_by_property_id: null, compare, drivers_property_id: drivers }));
    } catch (err: unknown) {
      setAnswer(null);
      setError(err instanceof ApiError ? err.message : "The groups could not be calculated.");
    } finally {
      setBusy(false);
    }
  }, [key, workspace.id]);
  useEffect(() => {
    setAnswer(null);
    if (!live) void run();
  }, [live, run]);

  return (
    <div className="max-w-3xl space-y-3">
      <div className="flex items-end gap-2">
        <SelectField label="Category" className="w-56" value={property} onChange={(event) => setProperty(event.target.value)}>
          {options.map((item) => (
            <option key={item.id} value={item.id}>{item.name}</option>
          ))}
        </SelectField>
        {live ? <Button className="h-8" disabled={busy} onClick={() => void run()}>Read groups</Button> : null}
      </div>
      {error ? <Alert>{error}</Alert> : null}
      {answer?.result.status === "ok" ? (
        <>
          <RankedBars points={answer.result.series} drivers={answer.drivers} unit={answer.result.unit} currency={answer.result.currency} />
          {answer.drivers?.message ? <p className="text-xs text-[var(--muted)]">{answer.drivers.message}</p> : null}
          <p className="text-xs text-[var(--muted)]">
            This shows where the value and its change are. It does not show why.
            {answer.drivers && !answer.drivers.additive ? " The groups do not add up to the total for this metric." : ""}
          </p>
        </>
      ) : answer ? (
        <p className="text-sm text-[var(--muted)]">{answer.result.message ?? "No result."}</p>
      ) : busy ? (
        <p role="status" className="text-sm text-[var(--muted)]">Calculating…</p>
      ) : null}
    </div>
  );
}

function RelationshipTab({ workspace, metric, metrics, setup, found }: DetailProps) {
  const others = metrics.filter(
    (item) =>
      item.id !== metric.id &&
      item.executable &&
      (setup.grain ? item.compatible_date_properties.length > 0 : item.compatible_dimensions.some((dimension) => dimension.id === setup.group)),
  );
  const [other, setOther] = useState("");
  const [answer, setAnswer] = useState<RelationshipResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const query = JSON.stringify(found.query);
  useEffect(() => setAnswer(null), [query, other]);
  if (!setup.grain && !setup.group) return <p className="text-sm text-[var(--muted)]">Group the result by time or by a category to compare it with another metric.</p>;
  if (setup.split) return <p className="text-sm text-[var(--muted)]">Remove the split to compare this metric with another one.</p>;
  if (!others.length) return <p className="text-sm text-[var(--muted)]">No other metric can be calculated with the same grouping.</p>;
  const second = others.find((item) => item.id === other);
  const shared = (setup.filters ?? []).filter((item) => second?.compatible_dimensions.some((dimension) => dimension.id === item.property_id));

  async function compare() {
    if (!second) return;
    setError(null);
    try {
      setAnswer(
        await relateMetrics(workspace.id, found.query, {
          ...found.query,
          metric_id: second.id,
          ontology_revision_id: found.query.ontology_revision_id,
          filters: shared,
          date_property_id: found.query.date_property_id ? (second.compatible_date_properties.find((item) => item.id === found.query.date_property_id) ?? second.compatible_date_properties[0])?.id : null,
        }),
      );
    } catch (err: unknown) {
      setAnswer(null);
      setError(err instanceof ApiError ? err.message : "The relationship could not be calculated.");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-2">
        <SelectField label="Second metric" className="w-64" value={other} onChange={(event) => setOther(event.target.value)}>
          <option value="">Choose a metric</option>
          {others.map((item) => (
            <option key={item.id} value={item.id}>{item.name}</option>
          ))}
        </SelectField>
        <Button className="h-8" disabled={!second} onClick={() => void compare()}>Calculate relationship</Button>
      </div>
      {second && shared.length < setup.filters.length ? <p className="text-xs text-[var(--muted)]">Some filters do not exist for {second.name} and apply only to {metric.name}.</p> : null}
      {error ? <Alert>{error}</Alert> : null}
      {answer ? (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
          <Scatter
            points={answer.points}
            xName={answer.x.metric_name ?? metric.name}
            yName={answer.y.metric_name ?? second?.name ?? ""}
            xUnits={{ unit: answer.x.unit, currency: answer.x.currency }}
            yUnits={{ unit: answer.y.unit, currency: answer.y.currency }}
          />
          <div className="space-y-2 text-sm">
            {answer.status === "ok" ? (
              <>
                <p className="text-2xl font-semibold tabular-nums">{answer.correlation?.toFixed(2)}</p>
                <p>Pearson correlation over {answer.points.length} pairs: {answer.reading}.</p>
              </>
            ) : (
              <p>{answer.message}</p>
            )}
            {answer.limitations.map((item) => (
              <p key={item} className="text-xs text-[var(--muted)]">{item}</p>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function RecordsTab({ workspace, found, selected }: DetailProps) {
  const [page, setPage] = useState(1);
  const [answer, setAnswer] = useState<DrilldownResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const query = JSON.stringify(selected ? atPoint(found.query, selected.key, selected.split) : found.query);
  useEffect(() => setPage(1), [query]);
  useEffect(() => {
    let stale = false;
    drilldownMetric(workspace.id, { ...JSON.parse(query), page, page_size: 25 })
      .then((next) => !stale && (setAnswer(next), setError(null)))
      .catch((err: unknown) => !stale && setError(err instanceof ApiError ? err.message : "The records could not be read."));
    return () => {
      stale = true;
    };
  }, [workspace.id, query, page]);
  if (error) return <Alert>{error}</Alert>;
  if (!answer) return <p role="status" className="text-sm text-[var(--muted)]">Reading records…</p>;
  const total = answer.matching_row_count ?? answer.total_rows ?? 0;
  return (
    <div className="space-y-3">
      <h3 className="text-sm font-medium">Supporting records</h3>
      <p className="text-sm text-[var(--muted)]">
        {total} qualifying records{selected ? ` in ${[selected.split, formatKey(selected.key, true)].filter(Boolean).join(", ")}` : ""}. The number of records is not always the metric result.
      </p>
      <DataTable columns={answer.columns}>
        {answer.rows.map((row, index) => (
          <tr key={index}>
            {answer.columns.map((column) => (
              <td key={column} className="py-1.5 pr-4 whitespace-nowrap">{row[column] == null ? "—" : String(row[column])}</td>
            ))}
          </tr>
        ))}
      </DataTable>
      {total > 25 ? (
        <div className="flex items-center gap-3 text-sm">
          <Button disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <span className="text-[var(--muted)]">Page {page} of {Math.ceil(total / 25)}</span>
          <Button disabled={page * 25 >= total} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      ) : null}
    </div>
  );
}

function SourceTab({ found, metric, workspace }: DetailProps) {
  const { result, period } = found;
  const source = result.provenance;
  const rows: [string, string | null][] = [
    ["Data", modeLabel(result.execution_mode)],
    ["Calculation", `${metric.aggregation.replaceAll("_", " ")}${metric.filters.length ? `, with ${metric.filters.length} built-in ${metric.filters.length === 1 ? "filter" : "filters"}` : ""}`],
    ["Missing values", metric.null_treatment === "skip" ? "Left out" : metric.null_treatment],
    ["Source", source.source_resource ?? (source.dataset_id ? "Dataset in this workspace" : source.provider)],
    ["Source version", source.source_version ?? source.dataset_version_id],
    ["Data range", period.data_from && period.data_through ? formatRange(period.data_from, period.data_through) : null],
    ["Days with records", result.recorded_days == null ? null : `${result.recorded_days}${period.days ? ` of ${period.days}` : ""}`],
    ["Records used", result.source_row_count == null ? String(result.matching_row_count) : `${result.matching_row_count} of ${result.source_row_count}`],
    ["Records without a value", String(result.null_count)],
    ["Ontology revision", source.ontology_revision_number ? `r${source.ontology_revision_number}` : null],
    ["Source read", source.observed_at ? formatTime(source.observed_at) : null],
    ["Calculated", formatTime(result.computed_at)],
    ["Content hash", source.content_hash],
  ];
  return (
    <div className="space-y-3">
      <dl className="grid max-w-4xl gap-x-8 text-sm sm:grid-cols-2" data-testid="provenance-panel">
        {rows.filter(([, value]) => value).map(([name, value]) => (
          <div key={name} className="flex justify-between gap-4 border-b border-[var(--border)] py-1.5">
            <dt className="shrink-0 text-[var(--muted)]">{name}</dt>
            <dd className="min-w-0 text-right break-words">{value}</dd>
          </div>
        ))}
      </dl>
      {source.dataset_id && workspace.modules.some((item) => item.id === "data.hub" && item.enabled) ? (
        <Link href={workspaceHref(workspace.slug, `data/hub/${source.dataset_id}`)} className="text-sm text-[var(--accent)] hover:underline">
          Open dataset
        </Link>
      ) : null}
      <details className="text-sm">
        <summary className="cursor-pointer text-[var(--muted)]">All values</summary>
        <div className="mt-2">
          <ResultTable points={result.series} unit={result.unit} currency={result.currency} />
        </div>
      </details>
    </div>
  );
}

function SaveView({ workspaceId, metric, request, chart, onSaved }: { workspaceId: string; metric: PublishedMetric; request: AnalysisResponse["query"] | null; chart: StudioState["chart"] | undefined; onSaved: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  useEffect(() => setMessage(null), [request]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!request) return;
    try {
      await createView(workspaceId, { name: name.trim(), metric_id: metric.id, ontology_revision_id: request.ontology_revision_id, query: request, chart_type: chart ?? "kpi" });
      await onSaved();
      setName("");
      setMessage("Saved with its current dates.");
    } catch (err: unknown) {
      setMessage(err instanceof ApiError ? err.message : "The view could not be saved.");
    }
  }
  return (
    <form onSubmit={(event) => void submit(event)} className="w-full sm:w-auto">
      <div className="flex gap-2">
        <input
          aria-label="View name"
          placeholder="Name this view"
          required
          minLength={2}
          maxLength={160}
          value={name}
          onChange={(event) => setName(event.target.value)}
          className="h-8 min-w-0 flex-1 rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-2 text-[13px] sm:w-44"
        />
        <Button type="submit" className="h-8" disabled={!request}>Save view</Button>
      </div>
      <p role="status" className="mt-1 text-xs text-[var(--muted)]">{message}</p>
    </form>
  );
}

function SavedViews({ workspaceId, views, canEdit, onOpen, onChanged }: { workspaceId: string; views: AnalyticalView[]; canEdit: boolean; onOpen: (view: AnalyticalView) => void; onChanged: () => Promise<unknown> }) {
  const [error, setError] = useState<string | null>(null);
  const act = (work: Promise<unknown>) =>
    void work.then(onChanged).then(() => setError(null)).catch((err: unknown) => setError(err instanceof ApiError ? err.message : "The view could not be changed."));
  if (!views.length) return null;
  return (
    <div>
      <h2 className="px-2 text-xs text-[var(--muted)]">Saved views</h2>
      {error ? <Alert>{error}</Alert> : null}
      <ul>
        {views.map((view) => (
          <li key={view.id} className="group rounded-md px-2 py-1.5 hover:bg-[var(--surface-2)]">
            <button type="button" className="w-full text-left text-[13px]" onClick={() => onOpen(view)}>
              {view.name}
            </button>
            {view.uses_current_revision ? null : <p className="text-xs text-[var(--warn)]">Uses an earlier ontology revision.</p>}
            {canEdit ? (
              <p className="flex flex-wrap gap-x-3 text-xs text-[var(--muted)]">
                {view.uses_current_revision ? null : (
                  <button type="button" className="min-h-6 hover:underline" onClick={() => act(patchView(workspaceId, view.id, { adopt_current_revision: true }))}>
                    Update
                  </button>
                )}
                <button type="button" className="min-h-6 hover:underline" aria-label={`Duplicate view: ${view.name}`} onClick={() => act(duplicateView(workspaceId, view.id))}>
                  Duplicate
                </button>
                <button type="button" className="min-h-6 hover:underline" aria-label={`Remove view: ${view.name}`} onClick={() => window.confirm(`Remove the saved view "${view.name}"?`) && act(deleteView(workspaceId, view.id))}>
                  Remove
                </button>
              </p>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
