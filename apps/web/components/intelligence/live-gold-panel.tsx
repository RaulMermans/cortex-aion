"use client";

import { useState } from "react";
import { fetchJson } from "@/lib/api";
import { Button } from "@/components/ui/button";

type LiveGold = {
  status: string;
  source: string;
  message?: string;
  delta_version: number | null;
  observed_at?: string;
  row_count?: number;
  date_from?: string | null;
  date_to?: string | null;
  recorded_net_revenue?: string | null;
  recorded_gross_margin?: string | null;
  warnings?: string[];
};

export function LiveGoldPanel({ workspaceId }: { workspaceId: string }) {
  const [result, setResult] = useState<LiveGold | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  async function refresh() {
    setBusy(true);
    setResult(null);
    setError(false);
    try {
      setResult(await fetchJson<LiveGold>(`/api/v1/workspaces/${workspaceId}/intelligence/live-gold`));
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">RetailSur · Live Gold</h2>
          <p className="text-sm text-[var(--muted)]">Read-only Azure Delta snapshot · separate from published ontology metrics.</p>
        </div>
        <Button type="button" disabled={busy} onClick={() => void refresh()}>
          {busy ? "Reading Azure…" : "Refresh live data"}
        </Button>
      </div>
      {error ? <p role="alert" className="text-sm">Live query unavailable. No cached or demo values substituted.</p> : null}
      {!result && !busy && !error ? <p className="text-sm text-[var(--muted)]">No live query performed yet.</p> : null}
      {result ? (
        <div className="space-y-2 text-sm" aria-live="polite">
          <p className="text-[var(--muted)]">{result.source} · {result.status.replaceAll("_", " ")}</p>
          {result.status === "ok" || result.status === "empty" ? (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <div><p className="text-xs text-[var(--muted)]">Recorded net revenue (EUR)</p><p className="text-xl font-semibold">{result.recorded_net_revenue ?? "—"}</p></div>
                <div><p className="text-xs text-[var(--muted)]">Recorded gross margin (EUR)</p><p className="text-xl font-semibold">{result.recorded_gross_margin ?? "—"}</p></div>
              </div>
              <p>Delta v{result.delta_version} · {result.row_count} rows · {result.date_from ?? "—"} to {result.date_to ?? "—"}</p>
              <p className="text-[var(--muted)]">Read at {result.observed_at}</p>
              {result.warnings?.map((warning) => <p key={warning} className="text-[var(--muted)]">{warning}</p>)}
            </>
          ) : <p>{result.message ?? "Live source unavailable."}</p>}
        </div>
      ) : null}
    </section>
  );
}
