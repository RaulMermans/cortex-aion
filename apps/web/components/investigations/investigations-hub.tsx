"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { createInvestigation, fetchInvestigations, statusTone } from "@/lib/investigations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { InvestigationListResponse } from "@/lib/types";

export function InvestigationsHub() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";
  const [data, setData] = useState<InvestigationListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [priority, setPriority] = useState("");
  const [title, setTitle] = useState("");
  const [question, setQuestion] = useState("");

  const load = useCallback(async () => {
    if (!workspace) return;
    const payload = await fetchInvestigations(workspace.id, {
      q: q || undefined,
      status: status || undefined,
      category: category || undefined,
      priority: priority || undefined,
    });
    setData(payload);
  }, [workspace, q, status, category, priority]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Investigations unavailable."));
  }, [load]);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    if (!workspace) return;
    await createInvestigation(workspace.id, { title, business_question: question || undefined });
    setTitle("");
    setQuestion("");
    await load();
  }

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!data) return <p className="text-sm text-[var(--muted)]">Loading investigations…</p>;

  return (
    <div className="space-y-5">
      <AgentScreenSync module="investigations" />
      <header className="space-y-1">
        <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Decision center</p>
        <h1 className="text-2xl font-semibold">Investigations</h1>
        <p className="max-w-3xl text-sm text-[var(--muted)]">
          Persistent cases for evidence, hypotheses, findings and decisions. Counts come from stored records, not
          estimated completion percentages.
        </p>
      </header>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="In registry" value={data.total} />
        <Stat label="Open" value={data.open_count} />
        <Stat label="Resolved" value={data.resolved_count} />
      </div>
      <div className="flex flex-wrap gap-2">
        <input
          aria-label="Search investigations"
          value={q}
          onChange={(event) => setQ(event.target.value)}
          placeholder="Search title"
          className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
        />
        <select aria-label="Status filter" value={status} onChange={(event) => setStatus(event.target.value)} className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm">
          <option value="">All statuses</option>
          {["open", "investigating", "awaiting_evidence", "resolved", "archived"].map((item) => (
            <option key={item} value={item}>
              {item.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        <select aria-label="Category filter" value={category} onChange={(event) => setCategory(event.target.value)} className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm">
          <option value="">All categories</option>
          {["business_performance", "data_quality", "operational_issue", "customer_intelligence", "data_availability", "general"].map((item) => (
            <option key={item} value={item}>
              {item.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        <select aria-label="Priority filter" value={priority} onChange={(event) => setPriority(event.target.value)} className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm">
          <option value="">All priorities</option>
          {["low", "medium", "high", "critical"].map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>
      {canEdit ? (
        <form onSubmit={(event) => void onCreate(event)} className="grid gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 sm:grid-cols-[1fr_1fr_auto]">
          <input
            required
            aria-label="Investigation title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="New investigation title"
            className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
          />
          <input
            aria-label="Business question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Business question"
            className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
          />
          <Button type="submit" variant="primary">
            Create investigation
          </Button>
        </form>
      ) : null}
      <table className="w-full text-left text-sm">
        <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
          <tr>
            <th className="py-2">Investigation</th>
            <th>Status</th>
            <th>Priority</th>
            <th>Category</th>
            <th>Evidence</th>
            <th>Updated</th>
          </tr>
        </thead>
        <tbody>
          {data.investigations.map((item) => (
            <tr key={item.id} className="border-t border-[var(--border)]">
              <td className="py-2">
                <Link href={workspaceHref(workspace.slug, `investigations/${item.id}`)} className="font-medium hover:underline">
                  {item.title}
                </Link>
                <p className="text-xs text-[var(--muted)]">
                  {item.reference}
                  {item.demonstration ? " · demonstration" : ""}
                </p>
              </td>
              <td>
                <Badge tone={statusTone(item.status)}>{item.status.replaceAll("_", " ")}</Badge>
              </td>
              <td>{item.priority}</td>
              <td>{item.category.replaceAll("_", " ")}</td>
              <td>{item.evidence_count}</td>
              <td className="text-xs text-[var(--muted)]">{item.updated_at.slice(0, 10)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!data.investigations.length ? <p className="text-sm text-[var(--muted)]">No investigations match these filters.</p> : null}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-3">
      <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
    </div>
  );
}
