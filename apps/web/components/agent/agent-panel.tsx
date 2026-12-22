"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useAgentScreen } from "@/lib/agent-screen";
import { createConversation, createTurn, fetchAgentStatus, fetchConversation, listConversations, turnKeys } from "@/lib/agent";
import { ApiError } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { Button } from "@/components/ui/button";
import type { AgentResourceAttachment, AgentStatusResponse, ConversationDetail } from "@/lib/types";

export function AgentPanel() {
  const { state } = useWorkspaceContext();
  const { screen, detached, setDetached } = useAgentScreen();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [status, setStatus] = useState<AgentStatusResponse | null>(null);
  const [active, setActive] = useState<ConversationDetail | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [keys] = useState(turnKeys);

  const attachment = detached ? null : screen.attachment;
  const resource = useMemo<AgentResourceAttachment>(() => attachment ?? { resource_type: "none" }, [attachment]);

  useEffect(() => {
    if (!workspace) return;
    let cancelled = false;
    fetchAgentStatus(workspace.id)
      .then((payload) => {
        if (!cancelled) setStatus(payload);
      })
      .catch(() => {
        if (!cancelled) setStatus(null);
      });
    listConversations(workspace.id)
      .then(async (payload) => {
        const first = payload.conversations[0];
        if (!first) return;
        const detail = await fetchConversation(workspace.id, first.id);
        if (!cancelled) {
          setActive((current) => (current && current.messages.length > 0 ? current : detail));
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [workspace]);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!workspace || pending || !draft.trim()) return;
    setPending(true);
    setError(null);
    let conversation = active;
    try {
      if (!conversation) {
        conversation = await createConversation(workspace.id);
        setActive(conversation);
      }
      await createTurn(workspace.id, conversation.id, {
        content: draft.trim(),
        active_module: screen.active_module,
        resource,
        idempotency_key: keys.keyFor(conversation.id, draft.trim()),
      });
      keys.done();
      const detail = await fetchConversation(workspace.id, conversation.id);
      setActive(detail);
      setDraft("");
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "The connection was lost. Send again to retrieve the result.");
      if (conversation) {
        const detail = await fetchConversation(workspace.id, conversation.id).catch(() => null);
        if (detail) setActive(detail);
      }
    } finally {
      setPending(false);
    }
  }

  if (!workspace) {
    return <p className="text-sm text-[var(--muted)]">Resolve a workspace to use Aion.</p>;
  }
  const agentModule = workspace.modules.find((item) => item.id === "agent");
  if (!agentModule?.enabled) {
    return (
      <p className="text-sm text-[var(--muted)]">
        Aion is disabled in this workspace configuration. Direct URLs do not bypass that setting.
      </p>
    );
  }

  const contextLabel =
    resource.resource_type === "none"
      ? "This view"
      : resource.label || resource.metric_id || resource.record_identity || resource.resource_id || resource.resource_type;
  const connected = Boolean(status?.foundry_connected);
  const foundryLabel = connected
    ? "Foundry: verified turn"
    : status?.provider.reason === "configured_unverified"
      ? "Foundry: verification pending"
      : "Foundry not connected";

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-sm font-medium">Aion</p>
          <p className="text-[11px] text-[var(--muted)]">{foundryLabel}</p>
        </div>
        <Button
          variant="ghost"
          className="h-auto px-1 py-0 text-xs"
          disabled={resource.resource_type === "none" && !screen.attachment}
          onClick={() => setDetached(resource.resource_type !== "none")}
        >
          {resource.resource_type === "none" ? "Reattach" : "Detach"}
        </Button>
      </div>
      <p className="mt-2 truncate text-xs text-[var(--muted)]">{contextLabel}</p>
      <div className="mt-3 min-h-0 flex-1 space-y-3 overflow-auto">
        {error ? (
          <p role="alert" className="text-xs text-[var(--warn)]">
            {error}
          </p>
        ) : null}
        {active?.messages.slice(-6).map((message) => (
          <article key={message.id} className="text-xs leading-5">
            <p className="text-[10px] uppercase tracking-wide text-[var(--muted)]">
              {message.role === "assistant" ? "Aion" : "You"}
            </p>
            <p className="mt-0.5 whitespace-pre-wrap">{message.content}</p>
          </article>
        ))}
        {active?.turns.some((item) => item.status === "unavailable") ? (
          <p role="status" className="text-xs text-[var(--warn)]">
            Microsoft Foundry agent not connected.
          </p>
        ) : null}
      </div>
      <form onSubmit={send} className="mt-3">
        <label className="sr-only" htmlFor="aion-panel-composer">
          Message
        </label>
        <textarea
          id="aion-panel-composer"
          rows={3}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          className="w-full resize-none rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm"
          placeholder="Ask about this view"
        />
        <div className="mt-2 flex items-center justify-between gap-2">
          <Link href={workspaceHref(workspace.slug, "agent")} className="text-xs text-[var(--muted)] hover:underline">
            Open Agent
          </Link>
          <Button type="submit" variant="primary" disabled={pending || !draft.trim()}>
            {pending ? "Sending…" : "Send"}
          </Button>
        </div>
      </form>
    </div>
  );
}
