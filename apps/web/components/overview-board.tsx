"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { CircleAlert, Info, RefreshCw, TriangleAlert } from "lucide-react";
import { AskAion } from "@/components/ask-aion";
import { Delta, Histogram, PlotChart, RankedBars, Sparkline, type PointRef } from "@/components/intelligence/charts";
import { ObservationActions, type Observation } from "@/components/intelligence/observation-actions";
import { OnboardingPanel } from "@/components/onboarding-panel";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { AgentScreenSync } from "@/lib/agent-screen";
import { suggestedQuestions } from "@/lib/agent";
import { ApiError } from "@/lib/api";
import { fetchDashboard, patchUserPreferences } from "@/lib/customization";
import { formatHeadline, formatKey, formatRange, modeLabel, sourceLine } from "@/lib/intelligence";
import { workspaceHref } from "@/lib/modules";
import { MAX_ITEMS, readDraft, writeDraft } from "@/lib/report";
import { atPoint, COMPARISONS, PERIODS, studioHref } from "@/lib/studio";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { cn } from "@/lib/utils";
import type {
  AttentionItem,
  CompareWith,
  DashboardResponse,
  DashboardWidgetResult,
  Insight,
  MetricPayload,
  PeriodPreset,
  PresetId,
  ReportItem,
  WorkspaceDetail,
} from "@/lib/types";

const METRIC_TYPES = new Set(["metric", "metric_breakdown", "metric_trend", "metric_distribution"]);

export function OverviewBoard() {
  // The address holds the chosen period, and Next needs a boundary around components that read it.
  return (
    <Suspense>
      <CommandCenter />
    </Suspense>
  );
}

function CommandCenter() {
  const { state, generation, reload, demo } = useWorkspaceContext();
  const params = useSearchParams();
  const router = useRouter();
  const period = PERIODS.some(([id]) => id === params.get("period")) ? (params.get("period") as PeriodPreset) : "28d";
  const compare = COMPARISONS.some(([id]) => id === params.get("compare")) ? (params.get("compare") as CompareWith) : "previous_period";
  const [board, setBoard] = useState<DashboardResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);
  const workspaceId = state.kind === "ready" ? state.workspace.id : null;

  const load = useCallback(
    async (refresh = false) => {
      if (!workspaceId) return;
      const ticket = ++latest.current;
      setBusy(true);
      try {
        const next = await fetchDashboard(workspaceId, { period, compare, refresh });
        if (ticket !== latest.current) return;
        setBoard(next);
        setError(null);
      } catch (err: unknown) {
        if (ticket !== latest.current) return;
        setBoard(null);
        setError(err instanceof ApiError ? err.message : "The command center could not be loaded.");
      } finally {
        if (ticket === latest.current) setBusy(false);
      }
    },
    [workspaceId, period, compare],
  );
  useEffect(() => {
    void load();
  }, [load]);

  if (state.kind === "loading") return <p className="text-sm text-[var(--muted)]">Loading workspace…</p>;
  if (state.kind === "error") {
    return (
      <Alert>
        {state.message}
      </Alert>
    );
  }

  const { workspace } = state;
  const shown = board?.workspace_id === workspace.id ? board : null;
  const on = (id: string) => workspace.modules.some((item) => item.id === id && item.enabled);
  const setParam = (name: string, value: string) => {
    const next = new URLSearchParams(params.toString());
    next.set(name, value);
    router.replace(`${workspaceHref(workspace.slug, "overview")}?${next}`, { scroll: false });
  };

  async function choosePreset(preset: string) {
    if (!preset) return;
    try {
      await patchUserPreferences(workspace.id, { dashboard: { preset: preset as PresetId, widgets: [] } });
      await load();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "The view could not be changed.");
    }
  }

  function startReport(current: DashboardResponse) {
    const items = current.widgets.flatMap((widget): ReportItem[] => {
      const payload = widget.payload as unknown as MetricPayload;
      if (widget.status !== "ok" || !METRIC_TYPES.has(widget.type) || widget.type === "metric_distribution") return [];
      const chart = widget.type === "metric" ? "kpi" : widget.type === "metric_trend" ? "line" : "bar_horizontal";
      return [{ kind: "analysis", heading: widget.type === "metric_trend" ? `${widget.title} over time` : chart === "bar_horizontal" && payload.dimension ? `${widget.title} by ${payload.dimension.toLowerCase()}` : widget.title, chart_type: chart, query: { ...payload.query, compare, drivers_property_id: chart === "bar_horizontal" ? payload.drivers?.property_id : null } }];
    });
    const draft = readDraft(workspace.id);
    if (!draft.items.length) {
      writeDraft(workspace.id, {
        ...draft,
        title: draft.title || `${workspace.name} performance review`,
        period: current.period?.date_from ? formatRange(current.period.date_from, current.period.date_to) : "",
        items: [...items, { kind: "operations" } as ReportItem].slice(0, MAX_ITEMS),
      });
    }
    router.push(workspaceHref(workspace.slug, "intelligence/report"));
  }

  const metrics = shown?.widgets.filter((item) => METRIC_TYPES.has(item.type)) ?? [];
  const calculated = metrics.filter((item) => item.status === "ok");
  const dated = Boolean(shown?.period?.date_from);
  const mode = calculated[0]?.provenance;

  return (
    <div className="space-y-6" data-workspace-generation={generation}>
      <AgentScreenSync module="overview" />
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 lg:flex-nowrap">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold tracking-tight">{workspace.name}</h1>
          <p className="mt-1 max-w-3xl text-sm text-[var(--muted)]">
            {shown && calculated.length
              ? `${dated ? formatRange(shown.period?.date_from, shown.period?.date_to) : "All available data"}. ${MODE_SENTENCE[mode ?? ""] ?? ""}`
              : (workspace.description ?? "")}
          </p>
        </div>
        <div className="grid w-full grid-cols-2 items-end gap-2 sm:flex sm:w-auto">
          {shown ? (
            <SelectField label="View" value={shown.preset ?? ""} onChange={(event) => void choosePreset(event.target.value)} className="sm:w-32">
              {shown.preset ? null : <option value="">Custom</option>}
              {shown.presets.map((item) => (
                <option key={item.id} value={item.id} disabled={!item.available} title={item.reason ?? item.description}>
                  {item.name}
                </option>
              ))}
            </SelectField>
          ) : null}
          {calculated.length ? (
            <>
              <SelectField label="Period" value={period} onChange={(event) => setParam("period", event.target.value)} className="sm:w-36">
                {PERIODS.map(([id, name]) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </SelectField>
              <SelectField label="Compare with" value={period === "all" ? "none" : compare} disabled={period === "all"} onChange={(event) => setParam("compare", event.target.value)} className="sm:w-44">
                {COMPARISONS.map(([id, name]) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </SelectField>
            </>
          ) : null}
          <div className="flex gap-2">
            <Button className="h-8" onClick={() => void load(true)} disabled={busy} aria-label="Read all sources again" title="Read all sources again">
              <RefreshCw className={cn("size-3.5", busy && "animate-spin")} aria-hidden />
            </Button>
            {shown && calculated.length && on("intelligence") ? (
              <Button className="h-8" onClick={() => startReport(shown)}>
                Create report
              </Button>
            ) : null}
          </div>
        </div>
      </header>

      {error ? (
        <Alert>
          {error}{" "}
          <button type="button" className="underline" onClick={() => void load()}>
            Try again
          </button>
        </Alert>
      ) : null}
      <OnboardingPanel workspace={workspace} onChanged={reload} />
      {!shown && !error ? <Skeleton /> : null}
      {shown ? (
        <div className={cn("space-y-6 transition-opacity", busy && "opacity-60")} aria-busy={busy}>
          {metrics.length && !calculated.length ? <NoResults workspace={workspace} widgets={metrics} board={shown} connections={on("data.connections")} /> : null}
          <Performance widgets={calculated.length ? metrics : []} slug={workspace.slug} compare={compare} studio={on("intelligence")} note={shown.period_note} />
          <div className={cn("grid gap-6", calculated.length && "lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]")}>
            {calculated.length ? <Findings insights={shown.insights} compare={compare} /> : null}
            {/* The panel above already says that no metric can be calculated. */}
            <Attention items={shown.attention.filter((item) => item.kind !== "definition" || calculated.length || !metrics.length)} workspace={workspace} />
          </div>
          {on("agent") ? <AionPrompts board={shown} compare={compare} /> : null}
          <Services widgets={shown.widgets.filter((item) => !METRIC_TYPES.has(item.type))} workspace={workspace} />
          {!shown.widgets.length ? (
            <p className="text-sm text-[var(--muted)]">
              This view has no widgets.{" "}
              {demo ? null : (
                <Link href={workspaceHref(workspace.slug, "settings")} className="text-[var(--accent)] hover:underline">
                  Configure it in Settings
                </Link>
              )}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

const MODE_SENTENCE: Record<string, string> = {
  synthetic: "Synthetic demonstration data.",
  live: "Live data from connected sources.",
  historical: "Historical data.",
  uploaded: "Data from uploaded files.",
};

function Section({ title, aside, children, className }: { title: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("min-w-0", className)}>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-semibold">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

function Performance({ widgets, slug, compare, studio, note }: { widgets: DashboardWidgetResult[]; slug: string; compare: CompareWith; studio: boolean; note: string | null }) {
  const [selected, setSelected] = useState<{ widget: string; point: PointRef } | null>(null);
  useEffect(() => setSelected(null), [widgets]);
  if (!widgets.length) return null;
  const numbers = widgets.filter((item) => item.type === "metric");
  const trends = widgets.filter((item) => item.type === "metric_trend");
  const rest = widgets.filter((item) => item.type === "metric_breakdown" || item.type === "metric_distribution");
  const choose = (widget: string) => (point: PointRef) =>
    setSelected((current) => (current?.widget === widget && current.point.key === point.key ? null : { widget, point }));
  const chosen = widgets.find((item) => item.id === selected?.widget);
  const limits = [...new Set(widgets.flatMap((item) => (item.status === "ok" && item.provenance === "live" ? (item.payload as unknown as MetricPayload).warnings ?? [] : [])))];
  const strip = (id: string) => (chosen?.id === id && selected ? <SelectedPoint widget={chosen} point={selected.point} compare={compare} onClear={() => setSelected(null)} /> : null);

  return (
    <div className="space-y-6">
      {numbers.length ? (
        <Section title="What is happening">
          <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,240px),1fr))] gap-px overflow-hidden rounded-[var(--radius)] border border-[var(--border)] bg-[var(--border)]">
            {numbers.map((widget) => (
              <Indicator key={widget.id} widget={widget} slug={slug} compare={compare} studio={studio} />
            ))}
          </ul>
          {note ? <p className="mt-2 text-xs text-[var(--muted)]">{note}</p> : null}
        </Section>
      ) : null}
      {limits.length ? (
        <ul className="space-y-1 text-sm" aria-label="Limits of this data">
          {limits.map((item) => (
            <li key={item} className="flex items-start gap-2">
              <TriangleAlert className="mt-0.5 size-4 shrink-0 text-[var(--warn)]" aria-hidden />
              {item}
            </li>
          ))}
        </ul>
      ) : null}
      {trends.length || rest.length ? (
        <Section title="What has changed">
          <div className={cn("grid gap-4", trends.length && rest.length && "lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]")}>
            {trends.map((widget) => {
              const data = widget.payload as unknown as MetricPayload;
              return (
                <Panel key={widget.id} title={widget.title} detail={widget.status === "ok" ? `Per ${data.query.time_granularity}. Select a point to act on it.` : ""} widget={widget}>
                  <PlotChart
                    label={`${widget.title} over time`}
                    points={data.series ?? []}
                    previous={data.previous_series}
                    anomalies={(data.statistics?.anomalies ?? []).filter((item) => !item.split)}
                    grain={data.query?.time_granularity ?? null}
                    unit={data.unit}
                    currency={data.currency}
                    selected={selected?.widget === widget.id ? selected.point : null}
                    onSelect={choose(widget.id)}
                    height={300}
                  />
                  {strip(widget.id)}
                </Panel>
              );
            })}
            {rest.map((widget) => {
              const data = widget.payload as unknown as MetricPayload;
              return (
                <Panel
                  key={widget.id}
                  title={widget.type === "metric_breakdown" && data.dimension ? `${widget.title} by ${data.dimension.toLowerCase()}` : widget.title}
                  detail={widget.type === "metric_distribution" && data.statistics?.population ? `Distribution of ${data.statistics.population}. The dashed line is the median.` : ""}
                  widget={widget}
                >
                  {widget.type === "metric_breakdown" ? (
                    <>
                      <RankedBars points={data.series ?? []} drivers={data.drivers} unit={data.unit} currency={data.currency} limit={8} selected={selected?.widget === widget.id ? selected.point : null} onSelect={choose(widget.id)} />
                      {strip(widget.id)}
                    </>
                  ) : data.statistics?.status === "ok" ? (
                    <Histogram bins={data.statistics.histogram} median={data.statistics.summary?.median} unit={data.unit} currency={data.currency} height={260} />
                  ) : (
                    <p className="text-sm text-[var(--muted)]">{data.statistics?.message}</p>
                  )}
                </Panel>
              );
            })}
          </div>
        </Section>
      ) : null}
    </div>
  );
}

function Panel({ title, detail, widget, children }: { title: string; detail?: string; widget: DashboardWidgetResult; children: ReactNode }) {
  return (
    <article className="panel min-w-0 p-4">
      <h3 className="text-sm font-medium">{title}</h3>
      {detail ? <p className="mb-3 text-xs text-[var(--muted)]">{detail}</p> : <div className="mb-2" />}
      {widget.status === "ok" ? children : <p className="text-sm text-[var(--muted)]">{widget.message ?? "Unavailable"}</p>}
    </article>
  );
}

function Indicator({ widget, slug, compare, studio }: { widget: DashboardWidgetResult; slug: string; compare: CompareWith; studio: boolean }) {
  const data = widget.payload as unknown as MetricPayload;
  const ok = widget.status === "ok";
  const comparison = data.comparison;
  const body = (
    <>
      <span className="block truncate text-[13px] text-[var(--muted)]" title={widget.title}>
        {widget.title}
      </span>
      {ok ? (
        <>
          <span className="mt-1 block text-2xl font-semibold tracking-tight tabular-nums">{formatHeadline(data.value, data.unit, data.currency)}</span>
          <span className="mt-1 block min-h-8 text-xs text-[var(--muted)]">
            {comparison.status === "ok" ? (
              <>
                <Delta comparison={comparison} unit={data.unit} className="text-[var(--text)]" />
                {comparison.change_pct == null ? "Earlier value is zero" : ` from ${formatHeadline(comparison.previous_value, data.unit, data.currency)}`}
              </>
            ) : comparison.status === "not_comparable" ? (
              `No comparison. ${comparison.reason}`
            ) : null}
          </span>
          <span className="mt-2 block">
            <Sparkline points={data.series} grain={data.query.time_granularity ?? null} width={220} />
          </span>
          {sourceLine(data) ? <span className="mt-2 block text-xs break-words text-[var(--muted)]">{sourceLine(data)}</span> : null}
        </>
      ) : (
        <span className="mt-2 block text-sm text-[var(--muted)]">
          {modeLabel(widget.provenance ?? widget.status)}
          {widget.message && widget.message !== modeLabel(widget.provenance ?? "") ? `. ${widget.message}` : ""}
        </span>
      )}
    </>
  );
  return (
    <li className="min-w-0 bg-[var(--surface)]">
      {ok && studio ? (
        <Link href={studioHref(slug, data.query, null, compare)} className="block h-full p-4 hover:bg-[var(--surface-2)] focus-visible:-outline-offset-2">
          {body}
        </Link>
      ) : (
        <div className="p-4">{body}</div>
      )}
    </li>
  );
}

function SelectedPoint({ widget, point, compare, onClear }: { widget: DashboardWidgetResult; point: PointRef; compare: CompareWith; onClear: () => void }) {
  const data = widget.payload as unknown as MetricPayload;
  const found = data.series.find((item) => item.key === point.key);
  const unusual = data.statistics?.anomalies?.find((item) => item.key === point.key && !item.split);
  if (!found) return null;
  const grouped = !data.query.time_granularity;
  const observation: Observation = {
    title: `${widget.title}, ${formatKey(point.key, true)}`,
    query: atPoint(data.query, point.key, null),
    compare: grouped ? compare : "none",
    within: { query: data.query, compare, key: point.key, split: null },
  };
  return (
    <div className="mt-3 border-t border-[var(--border)] pt-3" role="region" aria-label="Selected value">
      <p className="mb-2 flex flex-wrap items-baseline gap-x-2 text-sm">
        <span className="font-medium">{formatKey(point.key, true)}</span>
        <span className="tabular-nums">{formatHeadline(found.value, data.unit, data.currency)}</span>
        {unusual ? <span className="text-[var(--muted)]">Unusual: about {formatHeadline(unusual.expected, data.unit, data.currency)} was expected.</span> : null}
        <button type="button" className="ml-auto min-h-6 text-xs text-[var(--muted)] hover:underline" onClick={onClear}>
          Clear selection
        </button>
      </p>
      <ObservationActions observation={observation} />
    </div>
  );
}

function Findings({ insights, compare }: { insights: Insight[]; compare: CompareWith }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <Section title="What to investigate" aside={insights.length ? <span className="text-xs text-[var(--muted)]">Calculated with fixed rules, not written by AI</span> : null}>
      {insights.length ? (
        <ul className="panel divide-y divide-[var(--border)]">
          {insights.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-expanded={open === item.id}
                className="flex w-full items-baseline gap-4 px-4 py-3 text-left hover:bg-[var(--surface-2)]"
                onClick={() => setOpen(open === item.id ? null : item.id)}
              >
                <span className="min-w-0 flex-1">
                  <span className="block text-sm">{item.title}</span>
                  <span className="mt-0.5 block text-xs text-[var(--muted)]">{item.basis}</span>
                </span>
                <span className="shrink-0 text-sm tabular-nums">{item.observed}</span>
              </button>
              {open === item.id ? (
                <div className="space-y-3 px-4 pb-4">
                  <p className="max-w-prose text-xs text-[var(--muted)]">
                    {item.method} {item.limitations.join(" ")} {modeLabel(item.execution_mode)} data.
                  </p>
                  <ObservationActions
                    observation={{
                      title: item.title,
                      query: item.query,
                      compare: item.type === "period_change" || item.type === "largest_driver" ? compare : "none",
                      prompt: `${item.title}. What does the evidence show, what could explain it, and what should we check first?`,
                    }}
                  />
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel px-4 py-3 text-sm text-[var(--muted)]">
          No change or unusual value passed the reporting rules in this period.
        </p>
      )}
    </Section>
  );
}

const LEVEL = {
  error: { Icon: CircleAlert, tone: "text-[var(--danger)]", name: "Error" },
  warning: { Icon: TriangleAlert, tone: "text-[var(--warn)]", name: "Warning" },
  info: { Icon: Info, tone: "text-[var(--muted)]", name: "Information" },
};
const KIND_MODULE: Record<AttentionItem["kind"], string> = {
  data_quality: "data.quality",
  pipeline: "data.pipelines",
  connection: "data.connections",
  definition: "data.connections",
  investigation: "investigations",
  approval: "approvals",
};
const PROVENANCE_NOTE: Record<string, string> = {
  synthetic_demonstration: "Synthetic.",
  historical_evidence: "Historical record, not current status.",
};

function Attention({ items, workspace }: { items: AttentionItem[]; workspace: WorkspaceDetail }) {
  return (
    <Section title="What needs attention">
      {items.length ? (
        <ul className="panel divide-y divide-[var(--border)]">
          {items.map((item) => {
            const { Icon, tone, name } = LEVEL[item.level];
            const open = workspace.modules.some((entry) => entry.id === KIND_MODULE[item.kind] && entry.enabled);
            const body = (
              <>
                <Icon className={cn("mt-0.5 size-4 shrink-0", tone)} aria-label={name} />
                <span className="min-w-0">
                  <span className="block text-sm">{item.title}</span>
                  <span className="mt-0.5 block text-xs text-[var(--muted)]">
                    {item.detail} {PROVENANCE_NOTE[item.provenance ?? ""] ?? ""}
                  </span>
                </span>
              </>
            );
            return (
              <li key={item.id}>
                {open ? (
                  <Link href={workspaceHref(workspace.slug, item.route)} className="flex gap-3 px-4 py-3 hover:bg-[var(--surface-2)]">
                    {body}
                  </Link>
                ) : (
                  <div className="flex gap-3 px-4 py-3">{body}</div>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="panel px-4 py-3 text-sm text-[var(--muted)]">No open issue is recorded in this workspace.</p>
      )}
    </Section>
  );
}

const WITHOUT_RESULTS = [
  "What data is available in this workspace, and what is missing?",
  "Which investigations are open, and what evidence do they have?",
  "Which operational or data issues are recorded?",
];

function AionPrompts({ board, compare }: { board: DashboardResponse; compare: CompareWith }) {
  const lead = board.widgets.find((item) => item.status === "ok" && METRIC_TYPES.has(item.type));
  const data = lead?.payload as unknown as MetricPayload | undefined;
  return (
    <Section title="Ask Aion" aside={<span className="text-xs text-[var(--muted)]">Opens a draft. You decide when to send it.</span>}>
      <div className="flex flex-wrap gap-2">
        {(data ? suggestedQuestions("overview") : WITHOUT_RESULTS).map((item) => (
            <AskAion
              key={item}
              label={item}
              prompt={item}
              className="h-auto text-left whitespace-normal"
              attachment={
                data && lead
                  ? { resource_type: "analytical_query", resource_id: data.metric_id, metric_id: data.metric_id, query: data.query, compare, label: `${lead.title}, ${formatRange(data.query.date_from, data.query.date_to)}` }
                  : undefined
              }
            />
          ))}
      </div>
    </Section>
  );
}

function NoResults({ workspace, widgets, board, connections }: { workspace: WorkspaceDetail; widgets: DashboardWidgetResult[]; board: DashboardResponse; connections: boolean }) {
  const reason = board.attention.find((item) => item.kind === "definition")?.detail;
  const names = Array.from(new Map(widgets.map((item) => [item.title, item])).values());
  return (
    <section className="panel grid gap-6 p-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
      <div>
        <h2 className="text-base font-semibold">No business results yet</h2>
        <p className="mt-2 max-w-prose text-sm text-[var(--muted)]">
          The metrics below are defined, but none can be calculated from an authorized source now. No financial metrics are shown here.
        </p>
        {reason ? <p className="mt-2 max-w-prose text-sm text-[var(--muted)]">{reason}</p> : null}
        {connections ? (
          <Link href={workspaceHref(workspace.slug, "data/connections")} className="mt-4 inline-block text-sm text-[var(--accent)] hover:underline">
            Review connections
          </Link>
        ) : null}
      </div>
      <ul className="divide-y divide-[var(--border)] text-sm">
        {names.map((item) => (
          <li key={item.id} className="flex flex-wrap justify-between gap-x-4 py-2">
            <span>{item.title}</span>
            <span className="text-[var(--muted)]">{modeLabel(item.provenance ?? "unavailable")}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Services({ widgets, workspace }: { widgets: DashboardWidgetResult[]; workspace: WorkspaceDetail }) {
  if (!widgets.length) return null;
  return (
    <Section title="Operations and decisions">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,300px),1fr))] gap-px overflow-hidden rounded-[var(--radius)] border border-[var(--border)] bg-[var(--border)]">
        {widgets.map((widget) => (
          <ServiceWidget key={widget.id} widget={widget} workspace={workspace} />
        ))}
      </div>
    </Section>
  );
}

const SERVICE_ROUTE: Record<string, [string, string]> = {
  quality_summary: ["data.quality", "data/quality"],
  pipeline_summary: ["data.pipelines", "data/pipelines"],
  connection_summary: ["data.connections", "data/connections"],
  recent_investigations: ["investigations", "investigations"],
  pending_approvals: ["approvals", "approvals"],
  saved_views: ["intelligence", "intelligence"],
};

type Named = { id?: string; title?: string; name?: string; status?: string; href?: string; reference?: string; provenance?: string; action_name?: string };

function ServiceWidget({ widget, workspace }: { widget: DashboardWidgetResult; workspace: WorkspaceDetail }) {
  const [moduleId, route] = SERVICE_ROUTE[widget.type] ?? ["", ""];
  const enabled = workspace.modules.some((item) => item.id === moduleId && item.enabled);
  const data = widget.payload as Record<string, number | undefined> & { items?: Named[]; runs?: Named[]; by_status?: Record<string, number> };
  const rows = (data.items ?? data.runs ?? []).slice(0, 4);
  const lead: Record<string, string> = {
    quality_summary: `${data.rules_failed ?? 0} failed, ${data.rules_passed ?? 0} passed and ${data.rules_not_evaluated ?? 0} unchecked rules in ${data.datasets_total ?? 0} datasets`,
    connection_summary: Object.entries(data.by_status ?? {}).map(([key, count]) => `${count} ${key.replaceAll("_", " ")}`).join(", "),
    recent_investigations: `${data.open_count ?? 0} open`,
    pending_approvals: `${data.total ?? 0} waiting for a decision`,
    pipeline_summary: `${data.pipelines ?? 0} registered. Latest recorded runs:`,
  };
  const link = (item: Named) =>
    widget.type === "recent_investigations" ? workspaceHref(workspace.slug, `investigations/${item.id}`)
    : widget.type === "pending_approvals" ? `${workspaceHref(workspace.slug, "approvals")}?proposal=${item.id}`
    : item.href ?? null;
  return (
    <article className="min-w-0 bg-[var(--surface)] p-4">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="text-sm font-medium">{widget.title}</h3>
        {enabled ? (
          <Link href={workspaceHref(workspace.slug, route)} className="text-xs text-[var(--muted)] hover:text-[var(--text)] hover:underline" aria-label={`Open ${widget.title}`}>
            Open
          </Link>
        ) : null}
      </div>
      <p className="mt-1 text-sm text-[var(--muted)]">{widget.status === "ok" ? lead[widget.type] : (widget.message ?? "Unavailable")}</p>
      {widget.status === "ok" && rows.length ? (
        <ul className="mt-2 space-y-1 text-[13px]">
          {rows.map((item, index) => {
            const text = item.title ?? item.name ?? item.action_name ?? item.reference ?? "Item";
            const href = link(item);
            return (
              <li key={item.id ?? index} className="flex items-baseline justify-between gap-3">
                {href ? (
                  <Link href={href} className="min-w-0 truncate hover:underline" title={text}>
                    {text}
                  </Link>
                ) : (
                  <span className="min-w-0 truncate" title={text}>{text}</span>
                )}
                {item.status ? <span className="shrink-0 text-xs text-[var(--muted)]">{item.status.replaceAll("_", " ")}</span> : null}
              </li>
            );
          })}
        </ul>
      ) : null}
    </article>
  );
}

function Skeleton() {
  return (
    <div className="space-y-6" role="status">
      <span className="sr-only">Calculating the command center</span>
      <div className="h-36 rounded-[var(--radius)] bg-[var(--surface)] motion-safe:animate-pulse" />
      <div className="h-80 rounded-[var(--radius)] bg-[var(--surface)] motion-safe:animate-pulse" />
    </div>
  );
}
