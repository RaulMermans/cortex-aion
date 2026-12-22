"use client";

import { AskAion } from "@/components/ask-aion";
import { useEffect, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { ApiError } from "@/lib/api";
import { fetchGovernanceOverview, riskTone, statusTone } from "@/lib/governance";
import { workspaceHref } from "@/lib/modules";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { Badge } from "@/components/ui/badge";
import { DataRow, DataTable } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import type { GovernanceOverview } from "@/lib/types";

export function GovernanceOverviewApp() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [overview, setOverview] = useState<GovernanceOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workspace) return;
    fetchGovernanceOverview(workspace.id)
      .then(setOverview)
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Governance unavailable."));
  }, [workspace]);

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!overview) return <p className="text-sm text-[var(--muted)]">Loading governance…</p>;

  return (
    <div className="space-y-8">
      <AgentScreenSync module="automations" />
      <PageHeader
        title="Governance"
        actions={
          <>
          <AskAion prompt="Which open investigations may need a governed follow-up, and what evidence supports that?" />
          <Link href={workspaceHref(workspace.slug, "approvals")} className="text-sm text-[var(--accent)] hover:underline">
            Approval Center
          </Link>
          </>
        }
      />
      <dl className="grid max-w-xl grid-cols-2 gap-x-8 gap-y-2 text-sm">
        <dt className="text-[var(--muted)]">Pending approval</dt>
        <dd className="font-medium">{overview.pending_count}</dd>
        <dt className="text-[var(--muted)]">Blocked</dt>
        <dd className="font-medium">{overview.blocked_count}</dd>
      </dl>
      {overview.connection_restrictions.length ? (
        <ul className="max-w-2xl space-y-1 text-sm text-[var(--muted)]">
          {overview.connection_restrictions.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}
      <section>
        <h2 className="mb-2 text-sm font-semibold">Enabled actions</h2>
        {overview.enabled_actions.length === 0 ? (
          <EmptyState title="No enabled actions" description="Policy currently denies proposing registered actions in this workspace." />
        ) : (
          <DataTable columns={["Action", "Kind", "Risk", "Execute"]}>
            {overview.enabled_actions.map((item) => (
              <DataRow key={item.id}>
                <td className="py-2.5 pr-4">
                  <p className="font-medium">{item.display_name}</p>
                  <p className="text-xs text-[var(--muted)]">{item.id}</p>
                </td>
                <td className="pr-4 text-[var(--muted)]">{item.kind.replaceAll("_", " ")}</td>
                <td className="pr-4">
                  <Badge tone={riskTone(item.risk)}>{item.risk}</Badge>
                </td>
                <td className="text-[var(--muted)]">{item.policy.can_execute ? "Local after approval" : "Not executable"}</td>
              </DataRow>
            ))}
          </DataTable>
        )}
      </section>
      <section>
        <h2 className="mb-2 text-sm font-semibold">Recent decisions</h2>
        {overview.recent_decisions.length === 0 ? (
          <p className="text-sm text-[var(--muted)]">No approvals or rejections yet.</p>
        ) : (
          <DataTable columns={["Action", "Decision", "When"]}>
            {overview.recent_decisions.map((item) => (
              <DataRow key={item.id}>
                <td className="py-2.5 pr-4">{item.action_name}</td>
                <td className="pr-4">
                  <Badge tone={statusTone(item.status)}>{item.status}</Badge>
                </td>
                <td className="text-[var(--muted)]">{(item.decided_at ?? item.updated_at).slice(0, 16).replace("T", " ")}</td>
              </DataRow>
            ))}
          </DataTable>
        )}
      </section>
      <section>
        <h2 className="mb-2 text-sm font-semibold">Recent activity</h2>
        {overview.recent_activity.length === 0 ? (
          <p className="text-sm text-[var(--muted)]">No governance events.</p>
        ) : (
          <ol className="space-y-2 text-sm">
            {overview.recent_activity.slice(0, 12).map((item) => (
              <li key={item.id}>
                <p>{item.summary}</p>
                <p className="text-[11px] text-[var(--muted)]">
                  {item.category.replaceAll("_", " ")} · {item.actor_id}
                </p>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
