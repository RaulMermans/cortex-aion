"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ApiError, fetchJson } from "@/lib/api";
import type { HealthResponse, SystemStatus } from "@/lib/types";
import { StateChip } from "@/components/status-chip";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";

type State =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; health: HealthResponse; status: SystemStatus };

export function SettingsPanel() {
  const { state: workspaceState } = useWorkspaceContext();
  const workspace = workspaceState.kind === "ready" ? workspaceState.workspace : null;
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchJson<HealthResponse>("/api/v1/health"), fetchJson<SystemStatus>("/api/v1/system/status")])
      .then(([health, status]) => {
        if (!cancelled) setState({ kind: "ready", health, status });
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

  return (
    <div className="max-w-2xl space-y-4">
      <h1 className="text-2xl font-semibold tracking-tight">Settings / system status</h1>
      <p className="text-sm text-[var(--muted)]">
        Local application configuration. Identity is server-controlled. This is not production multi-tenant security.
      </p>
      {workspace ? (
        <p className="text-sm">
          <Link href={workspaceHref(workspace.slug, "settings/workspaces")} className="text-[var(--accent)] hover:underline">
            Manage workspaces
          </Link>
        </p>
      ) : null}
      {state.kind === "loading" ? <p className="text-sm text-[var(--muted)]">Checking API…</p> : null}
      {state.kind === "error" ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          Backend unavailable. {state.message}
        </p>
      ) : null}
      {state.kind === "ready" ? (
        <dl className="divide-y divide-[var(--border)] rounded-lg border border-[var(--border)] bg-[var(--surface)]">
          {(
            [
              ["API health", state.health.status],
              ["Service", state.health.service],
              ["Version", state.status.version],
              ["Environment", state.status.environment],
              ["CORTEX_MODE", state.status.mode],
              ["Azure configured", String(state.status.azure_configured)],
              ["Data provider", state.status.data_provider.id],
              ["Agent provider", state.status.agent_provider.id],
              ["Agent reason", state.status.agent_provider.reason ?? "—"],
              ["Active workspace", workspace?.name ?? "—"],
              ["Workspace data", workspace?.data_provider.kind ?? "—"],
            ] as const
          ).map(([label, value]) => (
            <div key={label} className="flex items-center justify-between gap-4 px-4 py-3 text-sm">
              <dt className="text-[var(--muted)]">{label}</dt>
              <dd className="font-mono text-xs">{value}</dd>
            </div>
          ))}
        </dl>
      ) : null}
      {state.kind === "ready" ? (
        <p className="flex items-center gap-2 text-sm">
          Agent runtime: <StateChip state="unavailable" /> Microsoft Foundry is not configured.
        </p>
      ) : null}
    </div>
  );
}
