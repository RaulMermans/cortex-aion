"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { AgentScreenSync, useAgentScreen } from "@/lib/agent-screen";
import {
  createConversation,
  createTurn,
  fetchAgentStatus,
  fetchConversation,
  listConversations,
  patchConversation,
  suggestedQuestions,
  turnKeys,
} from "@/lib/agent";
import { ApiError } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { Button } from "@/components/ui/button";
import { ProposeActionButton } from "@/components/governance/propose-dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { ExecutionTimeline } from "@/components/agent/execution-timeline";
import type {
  AgentResourceAttachment,
  AgentStatusResponse,
  AgentTurn,
  ConversationDetail,
  ConversationSummary,
  MessageCitation,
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
  const [keys] = useState(turnKeys);
  const [timelineTurn, setTimelineTurn] = useState<AgentTurn | null>(null);
  const [harness, setHarness] = useState<"" | "horizon_metric" | "retailsur_investigation" | "provider_unavailable">("");

  const attachment = detached ? null : screen.attachment;
  const resource = useMemo<AgentResourceAttachment>(() => attachment ?? { resource_type: "none" }, [attachment]);
  const providerLabel = providerStatusLabel(status);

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
    let conversation = active;
    try {
      if (!conversation) {
        conversation = await createConversation(workspace.id);
        setActive(conversation);
      }
      const turn = await createTurn(workspace.id, conversation.id, {
        content,
        active_module: screen.active_module,
        resource,
        idempotency_key: keys.keyFor(conversation.id, content),
      });
      keys.done();
      const detail = await fetchConversation(workspace.id, conversation.id);
      setActive(detail);
      setTimelineTurn(turn);
      setDraft("");
      await loadList();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "The connection was lost. Send again to retrieve the result.");
      if (conversation) await openConversation(conversation.id).catch(() => undefined);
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
  const latestUnavailable = active?.turns.filter((item) => item.status === "unavailable" || item.status === "failed").at(-1);

  return (
    <div className="grid min-h-[calc(100vh-6rem)] gap-0 xl:grid-cols-[220px_minmax(0,1fr)]">
      <AgentScreenSync module="agent" attachment={attachment} />
      <aside className="border-r border-[var(--border)] pr-4">
        <PageHeader
          title="Aion Agent"
          description="Ask workspace questions. Foundry reasons; Cortex Aion retrieves authorized evidence."
          actions={
            <Button onClick={() => void startConversation()} variant="primary">
              New
            </Button>
          }
        />
        <p className="mb-3 text-xs text-[var(--muted)]">{providerLabel}</p>
        <ul className="space-y-0.5">
          {conversations.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className={`w-full rounded-md px-2 py-1.5 text-left text-sm ${
                  active?.id === item.id ? "bg-[var(--surface-2)]" : "hover:bg-[var(--surface-2)]"
                }`}
                onClick={() => void openConversation(item.id)}
              >
                <span className="block truncate">{item.title}</span>
                <span className="text-[11px] text-[var(--muted)]">{item.message_count} messages</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      <section className="flex min-h-[32rem] flex-col xl:pl-6">
        <header className="flex items-baseline justify-between gap-3 pb-3">
          <div>
            <p className="text-sm font-medium">{active?.title ?? "Conversation"}</p>
            {resource.resource_type !== "none" ? (
              <p className="text-xs text-[var(--muted)]">
                Context {resource.label || resource.metric_id || resource.resource_type}
              </p>
            ) : null}
          </div>
          <div className="flex flex-wrap gap-2">
            {active && resource.investigation_id ? (
              <ProposeActionButton
                label="Propose follow-up"
                actionId="investigation.follow_up"
                payload={{
                  investigation_id: resource.investigation_id,
                  description: `Follow-up from Aion conversation: ${active.title}`,
                }}
                origin={{ kind: "agent_context", conversation_id: active.id, investigation_id: resource.investigation_id }}
                justification="User-created from agent context. The agent cannot approve this proposal."
              />
            ) : null}
            {active && resource.pipeline_id ? (
              <ProposeActionButton
                label="Propose rerun"
                actionId="pipeline.rerun_request"
                payload={{
                  pipeline_id: resource.pipeline_id,
                  reason: `Rerun request from Aion conversation: ${active.title}`,
                }}
                origin={{ kind: "agent_context", conversation_id: active.id, pipeline_id: resource.pipeline_id }}
                justification="User-created from agent context. Azure will not be started."
              />
            ) : null}
            {active ? (
              <Button
                variant="ghost"
                onClick={() => void patchConversation(workspace.id, active.id, { archived: true }).then(loadList)}
              >
                Archive
              </Button>
            ) : null}
          </div>
        </header>
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="flex-1 space-y-4 overflow-auto py-2">
            {error ? (
              <p role="alert" className="text-sm text-[var(--warn)]">
                {error}
              </p>
            ) : null}
            {!active ? (
              <EmptyState
                title="Start from a business question"
                description="Suggested prompts fill the composer. They do not invoke the agent until you send."
                action={
                  <div className="mt-2 flex flex-col items-start gap-1">
                    {suggestedQuestions(screen.active_module).map((item) => (
                      <Button key={item} variant="ghost" className="h-auto justify-start px-0" onClick={() => setDraft(item)}>
                        {item}
                      </Button>
                    ))}
                  </div>
                }
              />
            ) : (
              active.messages.map((message) => (
                <article key={message.id} className="max-w-3xl text-sm">
                  <p className="text-[11px] font-medium tracking-wide text-[var(--muted)]">
                    <span className={message.role === "assistant" ? "text-[var(--accent)]" : undefined}>
                      {message.role === "assistant" ? "Aion" : "You"}
                    </span>
                    {message.demonstration ? " · integration demonstration" : ""}
                  </p>
                  <p className="mt-1 whitespace-pre-wrap leading-6">{message.content}</p>
                  <CitationList citations={message.citations ?? []} />
                </article>
              ))
            )}
            {latestUnavailable ? (
              <p role="status" className="text-sm text-[var(--warn)]">
                {latestUnavailable.error_detail ?? "Microsoft Foundry agent not connected."}
              </p>
            ) : null}
          </div>
          <div className="border-t border-[var(--border)] pt-3">
            <ExecutionTimeline events={timelineTurn?.events ?? []} />
            {status?.harness_enabled ? (
              <div className="mt-3 flex flex-wrap items-end gap-2">
                <label className="text-xs text-[var(--muted)]" htmlFor="harness-scenario">
                  Scenario
                  <select
                    id="harness-scenario"
                    className="mt-1 block rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1 text-sm"
                    value={harness}
                    onChange={(event) => setHarness(event.target.value as typeof harness)}
                  >
                    <option value="">Select a scenario</option>
                    <option value="horizon_metric">Horizon booking metric</option>
                    <option value="retailsur_investigation">RetailSur investigation evidence</option>
                    <option value="provider_unavailable">Controlled provider unavailable</option>
                  </select>
                </label>
                <Button disabled={!harness || pending} onClick={() => void runHarness()}>
                  Run demonstration
                </Button>
              </div>
            ) : null}
            <form onSubmit={send} className="mt-3">
              <label className="sr-only" htmlFor="aion-composer">
                Message
              </label>
              <textarea
                id="aion-composer"
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                rows={3}
                className="w-full resize-none rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm"
                placeholder="Ask about this workspace."
              />
              <div className="mt-2 flex justify-end">
                <Button type="submit" variant="primary" disabled={pending || !draft.trim()}>
                  {pending ? "Sending…" : "Send"}
                </Button>
              </div>
            </form>
          </div>
        </div>
      </section>
    </div>
  );
}

function CitationList({ citations }: { citations: MessageCitation[] }) {
  if (!citations.length) return null;
  return (
    <ul className="mt-2 flex flex-wrap gap-1">
      {citations.map((item) => (
        <li
          key={item.evidence_id}
          className="rounded border border-[var(--border)] px-1.5 py-0.5 text-[11px] text-[var(--muted)]"
        >
          {item.verified ? "Verified" : "Unverified"} · {item.title || item.kind || item.evidence_id}
        </li>
      ))}
    </ul>
  );
}

function providerStatusLabel(status: AgentStatusResponse | null) {
  if (!status) return "Checking provider status.";
  if (status.foundry_connected && status.provider.reason === "tools_verified") {
    return "Foundry tool integration verified on the last observed turn.";
  }
  if (status.foundry_connected) return "Foundry: last observed turn completed.";
  if (status.provider.reason === "configured_unverified") return "Foundry configured, unverified.";
  if (status.provider.reason === "rate_limited") return "Foundry rate limited on the last observed turn.";
  return "Microsoft Foundry agent not connected";
}
