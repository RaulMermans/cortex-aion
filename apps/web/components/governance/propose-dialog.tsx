"use client";

import { FormEvent, useMemo, useState } from "react";
import { createProposal } from "@/lib/governance";
import { workspaceHref } from "@/lib/modules";
import { ApiError } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { Button } from "@/components/ui/button";
import type { ProposalCreateRequest, ProposalOriginClaim } from "@/lib/types";

export function ProposeActionButton({
  label = "Propose action",
  actionId,
  payload,
  origin,
  justification,
}: {
  label?: string;
  actionId: string;
  payload: Record<string, unknown>;
  origin?: ProposalOriginClaim;
  justification?: string;
}) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [open, setOpen] = useState(false);
  if (!workspace) return null;
  return (
    <>
      <Button onClick={() => setOpen(true)}>{label}</Button>
      {open ? (
        <ProposeDialog
          actionId={actionId}
          payload={payload}
          origin={origin}
          justification={justification}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}

export function ProposeDialog({
  actionId,
  payload,
  origin,
  justification = "",
  onClose,
}: {
  actionId: string;
  payload: Record<string, unknown>;
  origin?: ProposalOriginClaim;
  justification?: string;
  onClose: () => void;
}) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [reason, setReason] = useState(justification);
  const [description, setDescription] = useState(String(payload.description ?? payload.reason ?? ""));
  const [error, setError] = useState<string | null>(null);
  const [createdId, setCreatedId] = useState<string | null>(null);
  const title = useMemo(
    () => (actionId === "pipeline.rerun_request" ? "Request pipeline rerun" : "Propose investigation follow-up"),
    [actionId],
  );

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!workspace) return;
    setError(null);
    const nextPayload =
      actionId === "pipeline.rerun_request"
        ? { ...payload, reason: description }
        : { ...payload, description };
    const body: ProposalCreateRequest = {
      action_id: actionId,
      payload: nextPayload,
      justification: reason,
      origin,
    };
    try {
      const created = await createProposal(workspace.id, body);
      setCreatedId(created.id);
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Proposal could not be created.");
    }
  }

  if (!workspace) return null;

  return (
    <div className="fixed inset-0 z-30 flex items-end justify-center bg-black/30 p-4 sm:items-center" role="dialog" aria-modal="true" aria-labelledby="propose-title">
      <form onSubmit={(event) => void submit(event)} className="w-full max-w-lg space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <h2 id="propose-title" className="text-base font-semibold">
            {title}
          </h2>
          <Button variant="ghost" onClick={onClose} aria-label="Close">
            Close
          </Button>
        </div>
        <p className="text-sm text-[var(--muted)]">Creates a governed proposal. Nothing executes against Azure.</p>
        <label className="block text-xs text-[var(--muted)]">
          Intended action
          <textarea
            required
            minLength={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className="mt-1 block min-h-20 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm text-[var(--text)]"
          />
        </label>
        <label className="block text-xs text-[var(--muted)]">
          Justification
          <textarea
            required
            minLength={3}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            className="mt-1 block min-h-20 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm text-[var(--text)]"
          />
        </label>
        {error ? (
          <p role="alert" className="text-sm text-[var(--warn)]">
            {error}
          </p>
        ) : null}
        {createdId ? (
          <p className="text-sm">
            Proposal saved.{" "}
            <a className="text-[var(--accent)] hover:underline" href={workspaceHref(workspace.slug, `approvals?proposal=${createdId}`)}>
              Open in Approvals
            </a>
          </p>
        ) : (
          <div className="flex justify-end gap-2">
            <Button onClick={onClose}>Cancel</Button>
            <Button type="submit" variant="primary">
              Create proposal
            </Button>
          </div>
        )}
      </form>
    </div>
  );
}
