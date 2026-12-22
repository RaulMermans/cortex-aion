"use client";

import { useState } from "react";
import Link from "next/link";
import { ApiError, fetchJson, sendJson } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { Button } from "@/components/ui/button";

type SemanticState = "not_connected" | "draft" | "published";

type LiveGold = {
  semantic_state?: SemanticState;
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

export function LiveGoldPanel({ workspaceId, workspaceSlug }: { workspaceId: string; workspaceSlug: string }) {
  const [result, setResult] = useState<LiveGold | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  const [agentAccess, setAgentAccess] = useState(false);
  const [connectError, setConnectError] = useState<string | null>(null);

  async function connect() {
    setBusy(true);
    setConnectError(null);
    try {
      const state = await sendJson<{ semantic_state: SemanticState }>(
        `/api/v1/workspaces/${workspaceId}/intelligence/live-gold/connect`,
        "POST",
        { agent_access: agentAccess },
      );
      setResult((current) => (current ? { ...current, semantic_state: state.semantic_state } : current));
    } catch (err: unknown) {
      setConnectError(err instanceof ApiError ? err.message : "The Gold metrics could not be added.");
    } finally {
      setBusy(false);
    }
  }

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
          <p className="text-sm text-[var(--muted)]">Read-only check of the Azure Gold table. Published metrics below use the same source.</p>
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
              {result.semantic_state === "not_connected" ? (
                <div className="space-y-2 border-t border-[var(--border)] pt-3">
                  <p>Add this table to the ontology draft as business metrics. Nothing is published until you review it.</p>
                  <label className="flex items-center gap-2">
                    <input type="checkbox" checked={agentAccess} onChange={(event) => setAgentAccess(event.target.checked)} />
                    Allow Aion to query these metrics
                  </label>
                  <Button type="button" disabled={busy} onClick={() => void connect()}>Add Gold metrics to the draft</Button>
                </div>
              ) : null}
              {result.semantic_state === "draft" ? (
                <p>
                  Gold metrics are in the ontology draft.{" "}
                  <Link href={workspaceHref(workspaceSlug, "ontology")} className="text-[var(--accent)] hover:underline">Review and publish</Link>
                </p>
              ) : null}
              {connectError ? <p role="alert">{connectError}</p> : null}
            </>
          ) : <p>{result.message ?? "Live source unavailable."}</p>}
        </div>
      ) : null}
    </section>
  );
}
