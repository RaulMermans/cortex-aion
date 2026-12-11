"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchJson } from "@/lib/api";
import type { InvestigationReport } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const EVIDENCE_COLS = [
  "unique_key",
  "agency",
  "complaint_type",
  "status",
  "closed_date",
  "quality_reason",
] as const;

type State =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; report: InvestigationReport };

export function InvestigationView() {
  const [state, setState] = useState<State>({ kind: "loading" });

  const run = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      const report = await fetchJson<InvestigationReport>("/api/v1/investigations/nyc311");
      setState({ kind: "ready", report });
    } catch (error: unknown) {
      const message = error instanceof ApiError ? error.message : "Backend unavailable.";
      setState({ kind: "error", message });
    }
  }, []);

  useEffect(() => {
    void run();
  }, [run]);

  function exportJson() {
    if (state.kind !== "ready") return;
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(state.report, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "cortex-aion-review.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="primary" onClick={() => void run()} disabled={state.kind === "loading"}>
          Run investigation
        </Button>
        <Button onClick={exportJson} disabled={state.kind !== "ready"}>
          Export evidence JSON
        </Button>
      </div>
      <p role="status" aria-live="polite" className="min-h-6 text-sm text-[var(--muted)]">
        {state.kind === "loading"
          ? "Reading configured batch…"
          : state.kind === "error"
            ? state.message
            : "Review ready."}
      </p>
      {state.kind === "error" ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {state.message}
        </p>
      ) : null}
      {state.kind === "ready" ? <Report report={state.report} /> : null}
    </div>
  );
}

function Report({ report }: { report: InvestigationReport }) {
  const demo = report.provenance.mode === "demo";
  return (
    <>
      <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
        <Badge tone={demo ? "accent" : "neutral"}>
          {demo ? "Synthetic demo — not Azure-connected" : "Azure-connected batch"}
        </Badge>
        <p className="mt-2 text-sm text-[var(--muted)]">{report.provenance.scope}</p>
      </section>
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {(
          [
            ["Batch records", report.batch_records],
            ["Accepted", report.silver_records],
            ["Flagged", report.quarantine_records],
            ["Closure exceptions", report.closure_exceptions],
          ] as const
        ).map(([label, value]) => (
          <div key={label} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
            <p className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">{label}</p>
            <p className="mt-1 font-mono text-2xl font-semibold tabular-nums">{value.toLocaleString()}</p>
          </div>
        ))}
      </section>
      <h2 className="text-lg font-semibold">Review queue</h2>
      {report.other_exceptions ? (
        <p className="text-sm text-[var(--warn)]">
          {report.other_exceptions} other quality exceptions are outside this review.
        </p>
      ) : null}
      {report.cases.length === 0 ? (
        <p className="text-sm text-[var(--muted)]">No closure-date exceptions in this batch.</p>
      ) : null}
      {report.cases.map((item) => (
        <section key={item.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-[11px] uppercase tracking-wide text-[var(--warn)]">Review required · {item.agency}</p>
          <h3 className="mt-1 text-base font-semibold">{item.title}</h3>
          <p className="mt-1 text-sm text-[var(--muted)]">
            {item.affected} of {item.agency_total} agency records ({item.exception_rate}%)
          </p>
          <h4 className="mt-3 text-sm font-medium">Finding</h4>
          <p className="text-sm text-[var(--muted)]">{item.finding}</p>
          <h4 className="mt-3 text-sm font-medium">Proposed action</h4>
          <p className="text-sm text-[var(--muted)]">{item.recommendation}</p>
          <p className="mt-2 text-sm text-[var(--warn)]">{item.limitation}</p>
          <details className="mt-3">
            <summary className="cursor-pointer text-sm text-[var(--accent)]">
              Inspect {item.evidence.length} supporting records
            </summary>
            <div className="mt-2 overflow-auto">
              <table className="w-full min-w-[720px] text-left text-xs">
                <thead>
                  <tr className="text-[var(--muted)]">
                    {EVIDENCE_COLS.map((col) => (
                      <th key={col} className="border-b border-[var(--border)] px-2 py-1 font-medium">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {item.evidence.map((row) => (
                    <tr key={row.unique_key}>
                      {EVIDENCE_COLS.map((col) => (
                        <td key={col} className="border-b border-[var(--border)] px-2 py-1 font-mono">
                          {row[col] || "—"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>
      ))}
      <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
        <h2 className="text-sm font-semibold">Evidence provenance</h2>
        <pre className="mt-2 overflow-auto whitespace-pre-wrap text-xs text-[var(--muted)]">
          {JSON.stringify(report.provenance, null, 2)}
        </pre>
      </section>
    </>
  );
}
