"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import { evidenceKind } from "@/components/intelligence/observation-actions";
import { Button } from "@/components/ui/button";
import { resolveAgentContext } from "@/lib/agent";
import { useAgentScreen } from "@/lib/agent-screen";
import { ApiError } from "@/lib/api";
import { fetchDashboard } from "@/lib/customization";
import { factsFrom } from "@/lib/demo";
import { workspaceHref } from "@/lib/modules";
import { atPoint } from "@/lib/studio";
import { useWorkspaceContext } from "@/lib/workspace-context";
import type { AgentResourceAttachment, AssembledContext, MetricPayload } from "@/lib/types";

/**
 * Aion in the public demonstration. The evidence is calculated by the server for whatever is selected;
 * the reply is a fixed text. No model is called, and the screen says so.
 */
export function DemoAion({ page = false }: { page?: boolean }) {
  const { state } = useWorkspaceContext();
  const { screen, attachment, draft, setPanelOpen } = useAgentScreen();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [fallback, setFallback] = useState<AgentResourceAttachment | null>(null);
  const [context, setContext] = useState<AssembledContext | null>(null);
  const [error, setError] = useState<string | null>(null);
  const selected = attachment ?? fallback;
  const key = JSON.stringify(selected);
  const workspaceId = workspace?.id;

  useEffect(() => {
    if (!page || !workspaceId || attachment) return;
    fetchDashboard(workspaceId, { period: "28d", compare: "previous_period", refresh: false })
      .then((board) => {
        const widget = board.widgets.find((item) => item.type === "metric" && item.status === "ok");
        const query = (widget?.payload as unknown as MetricPayload | undefined)?.query;
        if (widget && query) setFallback({ resource_type: "analytical_query", resource_id: query.metric_id, metric_id: query.metric_id, label: widget.title, query, compare: "previous_period" });
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "The example could not be loaded."));
  }, [page, workspaceId, attachment]);

  useEffect(() => {
    const resource = JSON.parse(key) as AgentResourceAttachment | null;
    setContext(null);
    if (!workspaceId || !resource || resource.resource_type === "none") return;
    let cancelled = false;
    setError(null);
    resolveAgentContext(workspaceId, { active_module: screen.active_module, resource })
      .then((next) => !cancelled && setContext(next))
      .catch((err: unknown) => !cancelled && setError(err instanceof ApiError ? err.message : "The evidence could not be read."));
    return () => {
      cancelled = true;
    };
  }, [workspaceId, key, screen.active_module]);

  if (!workspace) return null;
  const evidence = context?.resource.relevant_evidence ?? [];
  const facts = factsFrom(evidence);
  const findings = evidence.flatMap((item) => (Array.isArray(item.findings) ? (item.findings as string[]) : []));
  const question = ((attachment || !page) && draft?.text) || (selected ? `What does the evidence for “${selected.label ?? "this"}” show, and what is still unknown?` : null);
  const query = selected?.query ? (selected.point_key ? atPoint(selected.query, selected.point_key, selected.point_split ?? null) : selected.query) : null;

  return (
    <div className={page ? "max-w-3xl space-y-6" : "flex h-full min-h-0 flex-col gap-4 overflow-auto"}>
      <header className="flex items-start justify-between gap-2">
        <div>
          {page ? <h1 className="text-lg font-semibold tracking-tight">Aion</h1> : <p className="text-sm font-medium">Aion</p>}
          <p className="text-xs text-[var(--muted)]">No AI model runs in this demonstration.</p>
        </div>
        {page ? null : (
          <Button variant="ghost" className="px-2" aria-label="Close Aion panel" onClick={() => setPanelOpen(false)}>
            <X className="size-4" />
          </Button>
        )}
      </header>
      {page ? (
        <p className="text-sm text-[var(--muted)]">
          In a private deployment Aion is a Microsoft Foundry agent. Before it answers, the server works out again what the person is looking at and hands Aion only that evidence. This page shows that step with real calculations, and a fixed example of a reply.
        </p>
      ) : null}
      {error ? <p role="alert" className="text-sm text-[var(--warn)]">{error}</p> : null}
      {!selected ? (
        <p className="text-sm text-[var(--muted)]">
          {!page && question ? (
            <span className="mb-3 block text-[var(--text)]">{question}</span>
          ) : null}
          {page ? "Loading an example…" : question ? "Answering this needs the live agent. For a figure, a chart point or an investigation, this panel shows the evidence Aion would receive." : "Select a figure, a chart point or a finding and choose Explain with Aion. The evidence it would receive appears here."}
        </p>
      ) : (
        <>
          {question ? (
            <section>
              <h2 className="text-xs text-[var(--muted)]">Question</h2>
              <p className="mt-1 text-sm">{question}</p>
            </section>
          ) : null}
          <section data-testid="demo-evidence">
            <h2 className="text-xs text-[var(--muted)]">{selected.resource_type === "analytical_query" ? "Evidence calculated by the server just now" : "Evidence read by the server"}</h2>
            {context ? (
              <dl className="mt-1 divide-y divide-[var(--border)] border-y border-[var(--border)] text-sm">
                {facts.map((fact, index) => (
                  <div key={index} className="flex justify-between gap-4 py-1.5">
                    <dt className="text-[var(--muted)]">{fact.name}</dt>
                    <dd className="min-w-[40%] text-right break-words tabular-nums">{fact.value}</dd>
                  </div>
                ))}
                {!facts.length ? <div className="py-1.5 text-[var(--muted)]">Nothing could be read for this selection.</div> : null}
              </dl>
            ) : error ? null : (
              <p className="mt-1 text-sm text-[var(--muted)]">Calculating…</p>
            )}
          </section>
          {context && facts.length ? (
            <section className="rounded-[var(--radius)] border border-dashed border-[var(--border)] p-3 text-sm">
              <h2 className="text-xs font-medium">Example reply. Fixed text, not written by AI.</h2>
              <p className="mt-2">
                {selected.resource_type !== "analytical_query" ? "These are the stored facts for this selection. They describe the moment they were recorded." : findings.length ? "The evidence contains observations that passed the reporting rules:" : "The figures above are what the evidence supports. No observation passed the reporting rules for unusual or large changes."}
              </p>
              {findings.length ? (
                <ul className="mt-1 list-disc space-y-1 pl-4">
                  {findings.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              ) : null}
              <p className="mt-2">
                What is still unknown: the evidence shows what was recorded, not why. A person should check the source records before acting.
              </p>
            </section>
          ) : null}
          {query && context ? (
            <div className="flex flex-wrap items-center gap-2">
              <AttachToInvestigation payload={{ kind: evidenceKind(query), query, title: selected.label ?? undefined }} suggestedTitle={`Review: ${selected.label ?? "observation"}`} />
              {page ? (
                <Link href={workspaceHref(workspace.slug, "overview")} className="text-sm text-[var(--accent)] hover:underline">
                  Choose another figure
                </Link>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
