"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AskAion } from "@/components/ask-aion";
import { ReportView } from "@/components/intelligence/report-view";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { AgentScreenSync } from "@/lib/agent-screen";
import { ApiError } from "@/lib/api";
import { fetchInvestigations } from "@/lib/investigations";
import { workspaceHref } from "@/lib/modules";
import { download, MAX_ITEMS, renderReport, reportMarkdown, useReportDraft } from "@/lib/report";
import { cn } from "@/lib/utils";
import type { InvestigationSummary, ReportDocument, ReportItem, WorkspaceDetail } from "@/lib/types";

const KIND: Record<ReportItem["kind"], string> = {
  analysis: "Calculated result",
  investigation: "Investigation",
  operations: "Operations and data",
  note: "Text you wrote",
  aion: "Written by Aion",
};
const FIELD = "mt-1 block w-full rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-[13px] text-[var(--text)]";

export function ReportStudio({ workspace }: { workspace: WorkspaceDetail }) {
  const [draft, setDraft] = useReportDraft(workspace.id);
  const [report, setReport] = useState<ReportDocument | null>(null);
  const [cases, setCases] = useState<InvestigationSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  useEffect(() => {
    fetchInvestigations(workspace.id)
      .then((body) => setCases(body.investigations.filter((item) => item.status !== "archived")))
      .catch(() => setCases([]));
  }, [workspace.id]);

  const content = JSON.stringify(draft);
  const render = useCallback(async () => {
    const wanted = JSON.parse(content) as typeof draft;
    const ticket = ++latest.current;
    if (!wanted.items.length) {
      setReport(null);
      return;
    }
    setBusy(true);
    try {
      const next = await renderReport(workspace.id, wanted);
      if (ticket !== latest.current) return;
      setReport(next);
      setError(null);
    } catch (err: unknown) {
      if (ticket === latest.current) setError(err instanceof ApiError ? err.message : "The report could not be calculated.");
    } finally {
      if (ticket === latest.current) setBusy(false);
    }
  }, [content, workspace.id]);
  useEffect(() => {
    const handle = window.setTimeout(() => void render(), 500);
    return () => window.clearTimeout(handle);
  }, [render]);

  const items = draft.items;
  const setItems = (next: ReportItem[]) => setDraft({ ...draft, items: next });
  const add = (item: ReportItem) => setItems([...items, item]);
  const full = items.length >= MAX_ITEMS;
  const name = (draft.title || "executive-report").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "executive-report";
  const firstAnalysis = items.find((item) => item.kind === "analysis");

  function move(index: number, step: number) {
    const next = [...items];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    setItems(next);
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]">
      <AgentScreenSync module="intelligence" />
      <aside className="space-y-5 print:hidden">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Executive report</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Choose what goes in. Every number is calculated again when the report opens. The outline is kept in this browser only.
          </p>
        </div>
        <div className="space-y-3 text-xs text-[var(--muted)]">
          <label className="block">
            Title
            <input className={FIELD} maxLength={160} value={draft.title} placeholder="Executive report" onChange={(event) => setDraft({ ...draft, title: event.target.value })} />
          </label>
          <label className="block">
            Business objective
            <textarea className={FIELD} rows={3} maxLength={1000} value={draft.objective} placeholder="What decision should this report support?" onChange={(event) => setDraft({ ...draft, objective: event.target.value })} />
          </label>
          <label className="block">
            Reporting period
            <input className={FIELD} maxLength={80} value={draft.period} placeholder="Each result also states its own dates" onChange={(event) => setDraft({ ...draft, period: event.target.value })} />
          </label>
        </div>

        <section>
          <h2 className="mb-2 text-sm font-semibold">Contents</h2>
          {items.length ? (
            <ol className="panel divide-y divide-[var(--border)]">
              {items.map((item, index) => (
                <li key={index} className="space-y-1.5 px-3 py-2">
                  <div className="flex items-start gap-2">
                    <span className="min-w-0 flex-1 text-[13px]">
                      <span className="block break-words">{item.heading || report?.sections[index]?.heading || KIND[item.kind]}</span>
                      <span className="text-xs text-[var(--muted)]">{KIND[item.kind]}</span>
                    </span>
                    <span className="flex shrink-0">
                      <IconButton label={`Move section ${index + 1} up`} disabled={index === 0} onClick={() => move(index, -1)}>↑</IconButton>
                      <IconButton label={`Move section ${index + 1} down`} disabled={index === items.length - 1} onClick={() => move(index, 1)}>↓</IconButton>
                      <IconButton label={`Remove section ${index + 1}`} onClick={() => setItems(items.filter((_, at) => at !== index))}>✕</IconButton>
                    </span>
                  </div>
                  {item.kind === "note" ? (
                    <textarea
                      aria-label={item.heading ?? "Note"}
                      className={cn(FIELD, "mt-0")}
                      rows={4}
                      maxLength={4000}
                      value={item.text}
                      onChange={(event) => setItems(items.map((other, at) => (at === index ? { ...item, text: event.target.value || " " } : other)))}
                    />
                  ) : null}
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-[var(--muted)]">
              Nothing yet. Use Create report on{" "}
              <Link href={workspaceHref(workspace.slug, "overview")} className="text-[var(--accent)] underline">Overview</Link>, or Add to report on any result in{" "}
              <Link href={workspaceHref(workspace.slug, "intelligence")} className="text-[var(--accent)] underline">Intelligence</Link>.
            </p>
          )}
        </section>

        <section className="space-y-2">
          <h2 className="text-sm font-semibold">Add a section</h2>
          <div className="flex flex-wrap gap-2">
            <Button disabled={full || items.some((item) => item.kind === "operations")} onClick={() => add({ kind: "operations" })}>Operations and data</Button>
            <Button disabled={full} onClick={() => add({ kind: "note", heading: "Management summary", text: "Write the summary here." })}>Summary</Button>
            <Button disabled={full} onClick={() => add({ kind: "note", heading: "Recommended next steps", text: "1. " })}>Next steps</Button>
          </div>
          {cases.length ? (
            <SelectField
              label="Investigation"
              value=""
              disabled={full}
              onChange={(event) => {
                const found = cases.find((item) => item.id === event.target.value);
                if (found) add({ kind: "investigation", investigation_id: found.id, heading: found.title.slice(0, 160) });
              }}
            >
              <option value="">Add an investigation</option>
              {cases.map((item) => (
                <option key={item.id} value={item.id}>{item.reference}, {item.title}</option>
              ))}
            </SelectField>
          ) : null}
          <AskAion
            label="Draft a summary with Aion"
            prompt={`Prepare a short executive summary for "${draft.title || "this report"}". ${draft.objective ? `Objective: ${draft.objective} ` : ""}State what happened, what changed, what is uncertain and what to check next. Use only evidence you retrieve.`}
            attachment={
              firstAnalysis?.kind === "analysis"
                ? {
                    resource_type: "analytical_query",
                    metric_id: firstAnalysis.query.metric_id,
                    resource_id: firstAnalysis.query.metric_id,
                    query: firstAnalysis.query,
                    compare: firstAnalysis.query.compare,
                    label: report?.sections[items.indexOf(firstAnalysis)]?.heading ?? "First result in the report",
                  }
                : undefined
            }
          />
          <p className="text-xs text-[var(--muted)]">Aion sees the first result and can look up others. Use Add to report under its answer to include it.</p>
          {full ? <p className="text-xs text-[var(--muted)]">A report holds {MAX_ITEMS} sections.</p> : null}
        </section>
      </aside>

      <div className="min-w-0 space-y-3">
        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <Button variant="primary" disabled={!report} onClick={() => window.print()}>Print or save as PDF</Button>
          <Button disabled={!report} onClick={() => void reportMarkdown(workspace.id, draft).then((text) => download(new Blob([text], { type: "text/markdown" }), `${name}.md`)).catch(() => setError("The report could not be exported."))}>
            Export Markdown
          </Button>
          <Button disabled={!report} onClick={() => report && download(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }), `${name}.json`)}>
            Export JSON
          </Button>
          {items.length ? (
            <Button variant="ghost" className="ml-auto" onClick={() => window.confirm("Remove the title, the objective and every section of this report?") && setDraft({ title: "", objective: "", period: "", items: [] })}>
              Start over
            </Button>
          ) : null}
        </div>
        {error ? <Alert>{error}</Alert> : null}
        {report ? (
          <div className={cn("transition-opacity", busy && "opacity-60")} aria-busy={busy}>
            <ReportView report={report} />
          </div>
        ) : (
          <div className="panel flex min-h-80 items-center justify-center p-6 text-sm text-[var(--muted)]">
            {busy || (draft?.items.length && !error) ? "Calculating the report…" : "The report appears here."}
          </div>
        )}
      </div>
    </div>
  );
}

function IconButton({ label, children, ...props }: { label: string; children: string; disabled?: boolean; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} title={label} className="size-6 rounded text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)] disabled:opacity-30" {...props}>
      {children}
    </button>
  );
}
