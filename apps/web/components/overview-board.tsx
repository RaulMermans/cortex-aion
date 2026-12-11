"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { fetchJson, ApiError } from "@/lib/api";
import type { Capability, SystemStatus, WorkspaceSummary } from "@/lib/types";
import { StateChip } from "@/components/status-chip";

type LoadState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | {
      kind: "ready";
      status: SystemStatus;
      capabilities: Capability[];
      workspaces: WorkspaceSummary[];
    };

export function OverviewBoard() {
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchJson<SystemStatus>("/api/v1/system/status"),
      fetchJson<{ capabilities: Capability[] }>("/api/v1/capabilities"),
      fetchJson<{ workspaces: WorkspaceSummary[] }>("/api/v1/workspaces"),
    ])
      .then(([status, caps, spaces]) => {
        if (!cancelled) {
          setState({
            kind: "ready",
            status,
            capabilities: caps.capabilities,
            workspaces: spaces.workspaces,
          });
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          const message = error instanceof ApiError ? error.message : "Backend unavailable.";
          setState({ kind: "error", message });
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (state.kind === "loading") {
    return <p className="text-sm text-[var(--muted)]">Loading environment status…</p>;
  }
  if (state.kind === "error") {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {state.message} Start the API on port 8000.
      </p>
    );
  }

  const { status, capabilities, workspaces } = state;

  return (
    <div className="space-y-6">
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Environment", status.environment],
          ["Data mode", status.mode],
          ["API version", status.version],
          ["Agent", status.agent_provider.available ? "connected" : "not configured"],
        ].map(([label, value]) => (
          <div key={label} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
            <p className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">{label}</p>
            <p className="mt-1 font-medium">{value}</p>
          </div>
        ))}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold">Capabilities</h2>
        <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="bg-[var(--surface-2)] text-[11px] uppercase tracking-wide text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2 font-medium">Capability</th>
                <th className="px-3 py-2 font-medium">State</th>
                <th className="px-3 py-2 font-medium">Provenance</th>
                <th className="px-3 py-2 font-medium">Notes</th>
              </tr>
            </thead>
            <tbody>
              {capabilities.map((capability) => (
                <tr key={capability.id} className="border-t border-[var(--border)]">
                  <td className="px-3 py-2">{capability.title}</td>
                  <td className="px-3 py-2">
                    <StateChip state={capability.state} />
                  </td>
                  <td className="px-3 py-2 font-mono text-xs">{capability.provenance}</td>
                  <td className="px-3 py-2 text-[var(--muted)]">{capability.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold">Data domains</h2>
        <ul className="grid gap-3 md:grid-cols-2">
          {workspaces.map((workspace) => (
            <li key={workspace.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-medium">{workspace.title}</h3>
                <StateChip state={workspace.state} />
              </div>
              <p className="mt-2 text-sm text-[var(--muted)]">{workspace.notes}</p>
              {workspace.id === "nyc311" ? (
                <Link
                  href="/investigations/nyc311"
                  className="mt-3 inline-block text-sm text-[var(--accent)] hover:underline"
                >
                  Open NYC 311 investigation
                </Link>
              ) : null}
            </li>
          ))}
        </ul>
      </section>

      <p className="text-xs text-[var(--muted)]">
        RetailSur financial aggregates live in academic documentation only. They are not rendered as live KPIs.
      </p>
    </div>
  );
}
