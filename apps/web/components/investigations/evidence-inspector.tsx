"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { PlotChart, RankedBars, ResultTable } from "@/components/intelligence/charts";
import { provenanceLabel, provenanceTone } from "@/lib/operations";
import { formatHeadline, formatRange, formatTime } from "@/lib/intelligence";
import { findModuleByRoute, workspaceHref } from "@/lib/modules";
import { studioHref } from "@/lib/studio";
import { useWorkspaceContext } from "@/lib/workspace-context";
import type { AnalyticalQuery, EvidenceItem, SeriesPoint } from "@/lib/types";

export function EvidenceInspector({
  item,
  workspaceSlug,
}: {
  item: EvidenceItem;
  workspaceSlug: string;
}) {
  const { state } = useWorkspaceContext();
  const reachable = !item.href || state.kind !== "ready" || findModuleByRoute(state.workspace.modules, item.href.replace(/^\/w\/[^/]+\//, ""))?.enabled;
  const series = Array.isArray(item.snapshot.series) ? (item.snapshot.series as SeriesPoint[]) : [];
  const results = Array.isArray(item.snapshot.results)
    ? (item.snapshot.results as Array<Record<string, unknown>>)
    : [];
  const unit = typeof item.snapshot.unit === "string" ? item.snapshot.unit : null;
  const currency = typeof item.snapshot.currency === "string" ? item.snapshot.currency : null;
  const query = item.snapshot.query && item.kind.startsWith("analytical") ? (item.snapshot.query as AnalyticalQuery) : null;
  return (
    <article className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">{item.kind.replaceAll("_", " ")}</p>
          <h3 className="text-base font-semibold">{item.title}</h3>
        </div>
        <div className="flex flex-wrap gap-1">
          <Badge tone={provenanceTone(item.provenance)}>{provenanceLabel(item.provenance)}</Badge>
          {item.user_provided ? <Badge tone="warn">User provided</Badge> : <Badge tone="accent">Application resolved</Badge>}
          {!item.source_available ? <Badge tone="muted">Source unavailable</Badge> : null}
        </div>
      </div>
      <dl className="grid gap-2 text-xs sm:grid-cols-2">
        <Field label="Captured" value={formatTime(item.captured_at)} />
        <Field label="Observed" value={item.observed_at ? formatTime(item.observed_at) : "Unknown"} />
        <Field label="Evaluated" value={item.evaluated_at ? formatTime(item.evaluated_at) : "Unknown"} />
        {query?.date_from || query?.date_to ? <Field label="Period" value={formatRange(query.date_from, query.date_to)} /> : null}
        <Field label="Dataset version" value={item.dataset_version_id ?? "—"} />
        <Field label="Ontology revision" value={item.ontology_revision_id ?? "—"} />
        <Field label="Source" value={item.source_reference ?? "—"} />
      </dl>
      <SnapshotValue value={item.snapshot.value} unit={unit} currency={currency} />
      {item.snapshot.description ? <p className="text-sm">{String(item.snapshot.description)}</p> : null}
      {series.length > 0 ? (
        <div className="space-y-2">
          {item.kind === "analytical_timeseries" ? (
            <PlotChart points={series} grain={grainOf(series[0].key)} label={item.title} unit={unit} currency={currency} height={220} />
          ) : (
            <RankedBars points={series} unit={unit} currency={currency} limit={12} />
          )}
          {item.snapshot.truncated_field === "series" ? (
            <p className="text-xs text-[var(--muted)]">
              Shows {series.length} of {String(item.snapshot.original_count)} values: {series[0].label} to {series[series.length - 1].label}. The total covers all of them.
            </p>
          ) : null}
          <ResultTable points={series} unit={unit} currency={currency} />
        </div>
      ) : null}
      {results.length > 0 ? (
        <ul className="space-y-1 text-sm">
          {results.map((rule, index) => (
            <li key={index} className="flex justify-between gap-2 border-t border-[var(--border)] py-1">
              <span>
                {String(rule.kind ?? "rule")} {rule.column ? `· ${String(rule.column)}` : ""}
              </span>
              <Badge tone={String(rule.status) === "fail" ? "warn" : "accent"}>{String(rule.status ?? "")}</Badge>
            </li>
          ))}
        </ul>
      ) : null}
      {item.snapshot.note ? <p className="text-sm">{String(item.snapshot.note)}</p> : null}
      {item.limitations.map((limitation) => (
        <p key={limitation} className="text-xs text-[var(--muted)]">
          {limitation}
        </p>
      ))}
      {query ? (
        <Link href={studioHref(workspaceSlug, query, null, "none")} className="text-sm text-[var(--accent)] hover:underline">
          Open this analysis
        </Link>
      ) : item.href && reachable ? (
        <Link href={item.href.startsWith("/w/") ? item.href : workspaceHref(workspaceSlug, item.href.replace(/^\//, ""))} className="text-sm text-[var(--accent)] hover:underline">
          Open source resource
        </Link>
      ) : null}
    </article>
  );
}

function grainOf(key: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(key) ? "day" : /^\d{4}-W/.test(key) ? "week" : "month";
}

function SnapshotValue({ value, unit, currency }: { value: unknown; unit: string | null; currency: string | null }) {
  if (value == null) return null;
  if (typeof value === "object" && !Array.isArray(value)) {
    const rec = value as Record<string, unknown>;
    if (rec.value != null && typeof rec.value !== "object") {
      return (
        <p className="text-2xl font-semibold tabular-nums">
          {String(rec.value)}
          {rec.denominator != null ? <span className="text-base font-normal text-[var(--muted)]"> / {String(rec.denominator)}</span> : null}
          {typeof rec.unit === "string" ? <span className="ml-2 text-sm font-normal text-[var(--muted)]">{rec.unit}</span> : null}
        </p>
      );
    }
    return <pre className="overflow-auto rounded-md bg-[var(--surface-2)] p-2 text-xs">{JSON.stringify(rec, null, 2)}</pre>;
  }
  return <p className="text-2xl font-semibold tabular-nums">{typeof value === "string" || typeof value === "number" ? formatHeadline(value, unit, currency) : String(value)}</p>;
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="uppercase tracking-wide text-[var(--muted)]">{label}</dt>
      <dd className="break-all">{value}</dd>
    </div>
  );
}
