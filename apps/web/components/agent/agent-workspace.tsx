"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AgentScreenSync, useAgentScreen } from "@/lib/agent-screen";
import {
  createConversation,
  createTurn,
  fetchAgentStatus,
  fetchConversation,
  listConversations,
  patchConversation,
  suggestedQuestions,
} from "@/lib/agent";
import { ApiError } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ProductMark } from "@/components/shell/product-mark";
import { ExecutionTimeline } from "@/components/agent/execution-timeline";
import type {
  AgentResourceAttachment,
  AgentStatusResponse,
  AgentTurn,
  ConversationDetail,
  ConversationSummary,
} from "@/lib/types";

export function AgentWorkspace() {
  const { state } = useWorkspaceContext();
  const { screen, detached } = useAgentScreen();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [status, setStatus] = useState<AgentStatusResponse | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [active, setActive] = useState<ConversationDetail | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [timelineTurn, setTimelineTurn] = useState<AgentTurn | null>(null);
  const [harness, setHarness] = useState<"" | "horizon_metric" | "retailsur_investigation" | "provider_unavailable">("");

  const attachment = detached ? null : screen.attachment;
  const resource = useMemo<AgentResourceAttachment>(() => attachment ?? { resource_type: "none" }, [attachment]);

  const loadList = useCallback(async () => {
    if (!workspace) return;
    const [statusPayload, listed] = await Promise.all([
      fetchAgentStatus(workspace.id),
      listConversations(workspace.id),
    ]);
    setStatus(statusPayload);
    setConversations(listed.conversations);
  }, [workspace]);

  useEffect(() => {
    loadList().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Aion is unavailable."));
  }, [loadList]);

  async function openConversation(id: string) {
    if (!workspace) return;
    const detail = await fetchConversation(workspace.id, id);
    setActive(detail);
    setTimelineTurn(detail.turns.at(-1) ?? null);
  }

  async function startConversation() {
    if (!workspace) return;
    setError(null);
    const created = await createConversation(workspace.id);
    await loadList();
    setActive(created);
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!workspace || pending) return;
    const content = draft.trim();
    if (!content) return;
    setPending(true);
    setError(null);
    try {
      let conversation = active;
      if (!conversation) {
        conversation = await createConversation(workspace.id);
        setActive(conversation);
      }
      const turn = await createTurn(workspace.id, conversation.id, {
        content,
        active_module: screen.active_module,
        resource,
        idempotency_key: crypto.randomUUID(),
      });
      const detail = await fetchConversation(workspace.id, conversation.id);
      setActive(detail);
      setTimelineTurn(turn);
      setDraft("");
      await loadList();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Turn could not be stored.");
    } finally {
      setPending(false);
    }
  }

  async function runHarness() {
    if (!workspace || !harness || pending) return;
    setPending(true);
    setError(null);
    try {
      let conversation = active;
      if (!conversation) {
        conversation = await createConversation(workspace.id, "Integration demonstration");
        setActive(conversation);
      }
      const turn = await createTurn(workspace.id, conversation.id, {
        content: `Run labelled integration demonstration: ${harness}`,
        active_module: screen.active_module,
        resource,
        harness_scenario: harness,
        idempotency_key: crypto.randomUUID(),
      });
      const detail = await fetchConversation(workspace.id, conversation.id);
      setActive(detail);
      setTimelineTurn(turn);
      await loadList();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Demonstration could not run.");
    } finally {
      setPending(false);
    }
  }

  if (!workspace) return null;

  return (
    <div className="grid gap-4 xl:grid-cols-[240px_minmax(0,1fr)_280px]">
      <AgentScreenSync module="agent" attachment={attachment} />
      <aside className="space-y-3">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight">
            <ProductMark size={28} />
            Aion Agent
          </h1>
          <p className="mt-1 text-sm text-[var(--muted)]">Application foundation for the Microsoft Foundry agent.</p>
        </div>
        <Badge tone="warn">Microsoft Foundry agent not connected</Badge>
        <Button onClick={() => void startConversation()}>New conversation</Button>
        <ul className="space-y-1">
          {conversations.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-[var(--surface-2)]"
                onClick={() => void openConversation(item.id)}
              >
                <span className="block truncate">{item.title}</span>
                <span className="text-[11px] text-[var(--muted)]">{item.message_count} messages</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      <section className="flex min-h-[32rem] flex-col rounded-lg border border-[var(--border)] bg-[var(--surface)]">
        <header className="border-b border-[var(--border)] px-4 py-3">
          <p className="text-sm font-medium">{active?.title ?? "No conversation selected"}</p>
          <p className="text-xs text-[var(--muted)]">
            Provider: {status?.provider.reason ?? "not_configured"}. {status?.provider.detail ?? "Checking provider status."}
          </p>
        </header>
        <div className="flex-1 space-y-3 overflow-auto px-4 py-4">
          {error ? (
            <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
              {error}
            </p>
          ) : null}
          {!active ? (
            <div className="space-y-2">
              <p className="text-sm text-[var(--muted)]">Suggested questions populate the composer. They do not run an agent.</p>
              {suggestedQuestions(screen.active_module).map((item) => (
                <Button key={item} variant="ghost" className="w-full justify-start" onClick={() => setDraft(item)}>
                  {item}
                </Button>
              ))}
            </div>
          ) : (
            active.messages.map((message) => (
              <article
                key={message.id}
                className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm"
              >
                <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
                  {message.role}
                  {message.demonstration ? " · integration demonstration" : ""}
                </p>
                <p className="mt-1 whitespace-pre-wrap">{message.content}</p>
              </article>
            ))
          )}
          {active?.turns
            .filter((item) => item.status === "unavailable")
            .slice(-1)
            .map((item) => (
              <p
                key={item.id}
                role="status"
                className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm"
              >
                {item.error_detail ?? "Microsoft Foundry agent not connected."}
              </p>
            ))}
        </div>
        <form onSubmit={send} className="border-t border-[var(--border)] p-3">
          <label className="sr-only" htmlFor="aion-composer">
            Message
          </label>
          <textarea
            id="aion-composer"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            rows={3}
            className="w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm"
            placeholder="Ask about this workspace. Foundry will not answer until it is connected."
          />
          <div className="mt-2 flex items-center justify-between gap-2">
            <Button type="submit" variant="primary" disabled={pending || !draft.trim()}>
              {pending ? "Saving…" : "Send"}
            </Button>
            {active ? (
              <Button
                variant="ghost"
                onClick={() => void patchConversation(workspace.id, active.id, { archived: true }).then(loadList)}
              >
                Archive
              </Button>
            ) : null}
          </div>
        </form>
      </section>
      <aside className="space-y-4">
        <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <h2 className="text-sm font-semibold">Attached context</h2>
          <p className="mt-1 text-xs text-[var(--muted)]">
            {resource.resource_type === "none"
              ? "No optional resource is attached."
              : `${resource.resource_type}: ${resource.label || resource.resource_id || resource.metric_id}`}
          </p>
          {resource.ontology_revision_id ? (
            <p className="mt-1 font-mono text-[11px] text-[var(--muted)]">Revision {resource.ontology_revision_id}</p>
          ) : null}
        </section>
        {status?.harness_enabled ? (
          <section className="rounded-lg border border-[var(--warn-border)] bg-[var(--warn-bg)] p-4">
            <h2 className="text-sm font-semibold">Integration demonstration</h2>
            <p className="mt-1 text-xs">Explicit development harness. Not live Foundry execution.</p>
            <label className="mt-2 block text-xs" htmlFor="harness-scenario">
              Scenario
            </label>
            <select
              id="harness-scenario"
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm"
              value={harness}
              onChange={(event) => setHarness(event.target.value as typeof harness)}
            >
              <option value="">Select a scenario</option>
              <option value="horizon_metric">Horizon booking metric</option>
              <option value="retailsur_investigation">RetailSur investigation evidence</option>
              <option value="provider_unavailable">Controlled provider unavailable</option>
            </select>
            <Button className="mt-2 w-full" disabled={!harness || pending} onClick={() => void runHarness()}>
              Run demonstration
            </Button>
          </section>
        ) : null}
        <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <h2 className="text-sm font-semibold">Execution timeline</h2>
          <div className="mt-2">
            <ExecutionTimeline events={timelineTurn?.events ?? []} />
          </div>
        </section>
        <p className="text-xs text-[var(--muted)]">
          Capability inspector lives in{" "}
          <Link href={workspaceHref(workspace.slug, "settings")} className="text-[var(--accent)] hover:underline">
            Settings
          </Link>
          .
        </p>
      </aside>
    </div>
  );
}
