"use client";

import { AskAion } from "@/components/ask-aion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { AgentScreenSync } from "@/lib/agent-screen";
import { ApiError } from "@/lib/api";
import { fetchProposals, riskTone, statusTone } from "@/lib/governance";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { Badge } from "@/components/ui/badge";
import { DataRow, DataTable } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { ProposalPanel } from "@/components/governance/proposal-panel";
import type { ProposalSummary } from "@/lib/types";

const STATUSES = ["pending_approval", "draft", "approved", "rejected", "blocked", "cancelled"] as const;

export function ApprovalsApp() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const workspaceId = workspace?.id;
  const [proposals, setProposals] = useState<ProposalSummary[]>([]);
  const [status, setStatus] = useState("");
  const [actionId, setActionId] = useState("");
  const [risk, setRisk] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!workspace) return;
    const payload = await fetchProposals(workspace.id, {
      status: status || undefined,
      action_id: actionId || undefined,
      risk: risk || undefined,
    });
    setProposals(payload.proposals);
  }, [workspace, status, actionId, risk]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const fromQuery = params.get("proposal");
    if (fromQuery) setSelected(fromQuery);
    else if (params.get("next") === "pending" && workspaceId) {
      fetchProposals(workspaceId, { status: "pending_approval" })
        .then((body) => setSelected((current) => current ?? body.proposals[0]?.id ?? null))
        .catch(() => undefined);
    }
  }, [workspaceId]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Approvals unavailable."));
  }, [load]);

  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";
  const actions = useMemo(() => Array.from(new Set(proposals.map((item) => item.action_id))), [proposals]);

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }

  return (
    <div className="flex min-h-[calc(100vh-6rem)] flex-col">
      <AgentScreenSync module="approvals" />
      <PageHeader
        title="Approvals"
        actions={<AskAion prompt="Summarise the evidence behind the investigations that have proposals waiting for a decision." />}
      />
      <div className="mb-3 flex flex-wrap gap-2">
        <select aria-label="Filter by status" className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm" value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((item) => (
            <option key={item} value={item}>
              {item.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        <select aria-label="Filter by action" className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm" value={actionId} onChange={(event) => setActionId(event.target.value)}>
          <option value="">All actions</option>
          {actions.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
        <select aria-label="Filter by risk" className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm" value={risk} onChange={(event) => setRisk(event.target.value)}>
          <option value="">All risk</option>
          <option value="low">low</option>
          <option value="medium">medium</option>
          <option value="high">high</option>
        </select>
      </div>
      <div className="grid min-h-0 flex-1 gap-0 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="min-w-0">
          {proposals.length === 0 ? (
            <EmptyState title="No proposals" description="Filter is empty, or this workspace has no governed actions yet." />
          ) : (
            <DataTable columns={["Action", "Status", "Risk", "Origin", "Updated"]}>
              {proposals.map((item) => (
                <DataRow key={item.id} selected={selected === item.id} onClick={() => setSelected(item.id)}>
                  <td className="py-2.5 pr-4">
                    <p className="font-medium">{item.action_name}</p>
                    <p className="max-w-[45vw] truncate sm:max-w-md text-xs text-[var(--muted)]">{item.justification}</p>
                  </td>
                  <td className="pr-4">
                    <Badge tone={statusTone(item.status)}>{item.status.replaceAll("_", " ")}</Badge>
                  </td>
                  <td className="pr-4">
                    <Badge tone={riskTone(item.risk)}>{item.risk}</Badge>
                  </td>
                  <td className="pr-4 text-[var(--muted)]">{item.origin.replaceAll("_", " ")}</td>
                  <td className="whitespace-nowrap text-[var(--muted)]">{item.updated_at.slice(0, 16).replace("T", " ")}</td>
                </DataRow>
              ))}
            </DataTable>
          )}
        </div>
        {selected ? (
          <ProposalPanel
            workspaceId={workspace.id}
            workspaceSlug={workspace.slug}
            proposalId={selected}
            canEdit={canEdit}
            onChanged={() => void load()}
            onClose={() => setSelected(null)}
          />
        ) : null}
      </div>
    </div>
  );
}
