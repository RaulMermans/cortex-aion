"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { X } from "lucide-react";
import { useAgentScreen } from "@/lib/agent-screen";
import {
  createConversation,
  createTurn,
  fetchAgentStatus,
  fetchConversation,
  listConversations,
  suggestedQuestions,
  turnKeys,
} from "@/lib/agent";
import { addToReport } from "@/lib/report";
import { ApiError } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { Button } from "@/components/ui/button";
import type { AgentResourceAttachment, AgentStatusResponse, ConversationDetail } from "@/lib/types";

export function AgentPanel() {
  const { state } = useWorkspaceContext();
  const { screen, attachment, detached, setDetached, setPanelOpen, draft: asked } = useAgentScreen();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [status, setStatus] = useState<AgentStatusResponse | null>(null);
  const [active, setActive] = useState<ConversationDetail | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [keys] = useState(turnKeys);

  const composer = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const [reported, setReported] = useState<string | null>(null);

  useEffect(() => {
    if (!asked) return;
    setDraft(asked.text);
    composer.current?.focus();
  }, [asked]);
  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [active?.messages.length]);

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
        idempotency_key: keys.keyFor(conversation.id, `${draft.trim()}\n${JSON.stringify(resource)}`),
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
      ? "Nothing selected"
      : resource.label || resource.record_identity || resource.resource_type.replaceAll("_", " ");
  const aboutTurn = new Map(
    (active?.turns ?? []).map((turn) => [
      turn.user_message_id,
      turn.context.resource.selected_resource_type === "none" ? null : String(turn.context.untrusted?.resource_label ?? "") || null,
    ]),
  );
  const last = active?.turns.at(-1);
  const intelligence = workspace.modules.some((item) => item.id === "intelligence" && item.enabled);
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
          <p className="text-xs text-[var(--muted)]">{foundryLabel}</p>
        </div>
        <div className="flex">
          <Button variant="ghost" className="px-2 text-xs" disabled={pending || !active?.messages.length} onClick={() => setActive(null)}>
            New conversation
          </Button>
          <Button variant="ghost" className="px-2" aria-label="Close Aion panel" onClick={() => setPanelOpen(false)}>
            <X className="size-4" />
          </Button>
        </div>
      </div>
      <div className="mt-2 flex items-center gap-2 rounded-[var(--radius)] bg-[var(--surface-2)] px-2 py-1.5 text-xs">
        <span className="min-w-0 flex-1">
          <span className="text-[var(--muted)]">{resource.resource_type === "none" ? "" : "Looking at "}</span>
          {contextLabel}
        </span>
        {resource.resource_type !== "none" || detached ? (
          <button type="button" className="min-h-6 shrink-0 text-[var(--muted)] hover:text-[var(--text)] hover:underline" onClick={() => setDetached(!detached)}>
            {detached ? "Reattach" : "Detach"}
          </button>
        ) : null}
      </div>
      <div ref={log} className="mt-3 min-h-0 flex-1 space-y-4 overflow-auto">
        {!active?.messages.length ? (
          <div className="flex flex-col items-start gap-1">
            <p className="mb-1 text-xs text-[var(--muted)]">Choose a question to edit it. Nothing is sent until you press Send.</p>
            {suggestedQuestions(screen.active_module).map((item) => (
              <button
                key={item}
                type="button"
                className="w-full rounded-[var(--radius)] border border-[var(--border)] px-2.5 py-2 text-left text-[13px] hover:bg-[var(--surface-2)]"
                onClick={() => {
                  setDraft(item);
                  composer.current?.focus();
                }}
              >
                {item}
              </button>
            ))}
          </div>
        ) : null}
        {active?.messages.slice(-12).map((message) => (
          <article key={message.id} className="text-[13px] leading-5">
            <p className="text-xs text-[var(--muted)]">
              {message.role === "assistant" ? "Aion" : "You"}
              {aboutTurn.get(message.id) ? `, about ${aboutTurn.get(message.id)}` : ""}
            </p>
            <p className="mt-0.5 break-words whitespace-pre-wrap">{message.content}</p>
            {message.role === "assistant" ? (
              <p className="mt-1 flex flex-wrap items-center gap-x-3 text-xs text-[var(--muted)]">
                <span>
                  {message.citations?.length
                    ? `Evidence: ${message.citations.map((item) => item.title || item.kind || "source").join(", ")}`
                    : "No evidence cited."}
                </span>
                {intelligence ? (
                  <button
                    type="button"
                    className="min-h-6 hover:text-[var(--text)] hover:underline"
                    onClick={() => setReported(addToReport(workspace.id, { kind: "aion", message_id: message.id }) ? message.id : null)}
                  >
                    {reported === message.id ? "Added to report" : "Add to report"}
                  </button>
                ) : null}
              </p>
            ) : null}
          </article>
        ))}
        {error ? (
          <p role="alert" className="text-xs text-[var(--warn)]">
            {error}
          </p>
        ) : null}
        {last && (last.status === "unavailable" || last.status === "failed") ? (
          <p role="status" className="text-xs text-[var(--warn)]">
            {last.status === "unavailable" ? "Microsoft Foundry agent not connected. Your message is stored; no answer was made up." : (last.error_detail ?? "Aion could not answer.")}
          </p>
        ) : null}
      </div>
      <form onSubmit={send} className="mt-3">
        <label className="sr-only" htmlFor="aion-panel-composer">
          Message
        </label>
        <textarea
          id="aion-panel-composer"
          ref={composer}
          rows={4}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          className="w-full resize-none rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm"
          placeholder="Ask about this view"
        />
        <div className="mt-2 flex items-center justify-between gap-2">
          <Link href={workspaceHref(workspace.slug, "agent")} className="text-xs text-[var(--muted)] hover:underline">
            Open full conversation
          </Link>
          <Button type="submit" variant="primary" disabled={pending || !draft.trim()}>
            {pending ? "Sending…" : "Send"}
          </Button>
        </div>
      </form>
    </div>
  );
}
