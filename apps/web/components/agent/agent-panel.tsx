"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useAgentScreen } from "@/lib/agent-screen";
import {
  createConversation,
  createTurn,
  fetchAgentStatus,
  fetchConversation,
  listConversations,
  suggestedQuestions,
} from "@/lib/agent";
import { ApiError } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ProductMark } from "@/components/shell/product-mark";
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
    try {
      let conversation = active;
      if (!conversation) {
        conversation = await createConversation(workspace.id);
      }
      await createTurn(workspace.id, conversation.id, {
        content: draft.trim(),
        active_module: screen.active_module,
        resource,
        idempotency_key: crypto.randomUUID(),
      });
      const detail = await fetchConversation(workspace.id, conversation.id);
      setActive(detail);
      setDraft("");
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Message could not be stored.");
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
      ? "Workspace only"
      : resource.label || resource.metric_id || resource.record_identity || resource.resource_id || resource.resource_type;

  return (
    <div className="flex h-full flex-col">
      <p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">
        <ProductMark size={18} />
        Aion
      </p>
      <div className="mt-2 flex items-center gap-2">
        <Badge tone="warn">{status?.foundry_connected ? "Foundry: verified turn" : status?.provider.reason === "configured_unverified" ? "Foundry: verification pending" : "Foundry not connected"}</Badge>
      </div>
      <p className="mt-2 text-xs text-[var(--muted)]">{status?.provider.detail}</p>
      <dl className="mt-3 space-y-2 text-sm">
        <div>
          <dt className="text-[11px] uppercase tracking-wide text-[var(--muted)]">Module</dt>
          <dd>{screen.active_module}</dd>
        </div>
        <div>
          <dt className="text-[11px] uppercase tracking-wide text-[var(--muted)]">Attached context</dt>
          <dd>{contextLabel}</dd>
        </div>
      </dl>
      {resource.resource_type !== "none" ? (
        <Button className="mt-2" variant="ghost" onClick={() => setDetached(true)}>
          Remove optional context
        </Button>
      ) : (
        <Button className="mt-2" variant="ghost" disabled={!screen.attachment} onClick={() => setDetached(false)}>
          Reattach screen context
        </Button>
      )}
      <div className="mt-4 min-h-0 flex-1 space-y-2 overflow-auto">
        {error ? (
          <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-2 py-1.5 text-xs">
            {error}
          </p>
        ) : null}
        {active?.messages.slice(-6).map((message) => (
          <article key={message.id} className="rounded-md border border-[var(--border)] px-2 py-1.5 text-xs">
            <p className="uppercase tracking-wide text-[var(--muted)]">{message.role}</p>
            <p className="mt-1 whitespace-pre-wrap">{message.content}</p>
          </article>
        ))}
        {active?.turns.some((item) => item.status === "unavailable") ? (
          <p role="status" className="text-xs text-[var(--warn)]">
            Microsoft Foundry agent not connected.
          </p>
        ) : null}
      </div>
      <div className="mt-3 space-y-2">
        {suggestedQuestions(screen.active_module).slice(0, 3).map((item) => (
          <Button key={item} variant="ghost" className="h-auto w-full justify-start whitespace-normal text-left text-xs" onClick={() => setDraft(item)}>
            {item}
          </Button>
        ))}
        <form onSubmit={send}>
          <label className="sr-only" htmlFor="aion-panel-composer">
            Message
          </label>
          <textarea
            id="aion-panel-composer"
            rows={3}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            className="w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm"
          />
          <Button type="submit" variant="primary" className="mt-2 w-full" disabled={pending || !draft.trim()}>
            {pending ? "Saving…" : "Send"}
          </Button>
        </form>
        <Link href={workspaceHref(workspace.slug, "agent")} className="block text-sm text-[var(--accent)] hover:underline">
          Open full Agent workspace
        </Link>
      </div>
    </div>
  );
}
