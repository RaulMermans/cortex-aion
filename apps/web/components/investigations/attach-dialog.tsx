"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { attachEvidence, createInvestigation, fetchInvestigations } from "@/lib/investigations";
import { Button } from "@/components/ui/button";
import type { EvidenceAttachPayload, InvestigationSummary } from "@/lib/types";

export function AttachToInvestigation({
  payload,
  disabled,
  suggestedTitle,
}: {
  payload: EvidenceAttachPayload;
  disabled?: boolean;
  suggestedTitle?: string;
}) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<InvestigationSummary[]>([]);
  const [selected, setSelected] = useState("");
  const [title, setTitle] = useState("");
  const [question, setQuestion] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [attachedId, setAttachedId] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !workspace) return;
    fetchInvestigations(workspace.id)
      .then((body) => {
        setItems(body.investigations.filter((item) => item.status !== "archived"));
        // A named observation starts its own case unless the person picks one, so it is not filed under an unrelated title.
        if (!suggestedTitle) setSelected((current) => current || body.investigations.find((item) => item.status !== "archived")?.id || "");
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Investigations unavailable."));
  }, [open, workspace, suggestedTitle]);

  if (!workspace || !canEdit) return null;

  async function onAttach(event: FormEvent) {
    event.preventDefault();
    if (!workspace) return;
    setError(null);
    try {
      let investigationId = selected;
      if (!investigationId) {
        if (!title.trim()) {
          setError("Select an investigation or create one.");
          return;
        }
        const created = await createInvestigation(workspace.id, {
          title: title.trim(),
          business_question: question.trim() || undefined,
        });
        investigationId = created.id;
      }
      await attachEvidence(workspace.id, investigationId, payload);
      setAttachedId(investigationId);
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Could not attach evidence.");
    }
  }

  return (
    <div>
      <Button
        onClick={() => {
          // Each opening is a new attachment, also when the observation changed in between.
          setAttachedId(null);
          setError(null);
          if (suggestedTitle) setSelected("");
          setTitle((suggestedTitle ?? "").slice(0, 160));
          setOpen(true);
        }}
        disabled={disabled}
      >
        Add to investigation
      </Button>
      {open ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" onKeyDown={(event) => event.key === "Escape" && setOpen(false)} aria-label="Add to investigation">
          <form
            onSubmit={(event) => void onAttach(event)}
            className="w-full max-w-lg space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 shadow-xl"
          >
            <h2 className="text-lg font-semibold">Add to investigation</h2>
            <p className="text-sm text-[var(--muted)]">
              {payload.title ? `"${payload.title}" is` : "This is"} read again from its source and stored as it is now.
            </p>
            {error ? (
              <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
                {error}
              </p>
            ) : null}
            {attachedId ? (
              <p className="text-sm">
                Evidence attached.{" "}
                <Link
                  href={workspaceHref(workspace.slug, `investigations/${attachedId}`)}
                  className="text-[var(--accent)] hover:underline"
                >
                  Open investigation
                </Link>
              </p>
            ) : (
              <>
                <label className="block text-xs">
                  Existing investigation
                  <select
                    aria-label="Existing investigation"
                    autoFocus
                    value={selected}
                    onChange={(event) => setSelected(event.target.value)}
                    className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                  >
                    <option value="">Create new…</option>
                    {items.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.reference} · {item.title}
                      </option>
                    ))}
                  </select>
                </label>
                {!selected ? (
                  <>
                    <label className="block text-xs">
                      Title
                      <input
                        aria-label="New investigation title"
                        value={title}
                        onChange={(event) => setTitle(event.target.value)}
                        className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                      />
                    </label>
                    <label className="block text-xs">
                      Business question
                      <input
                        aria-label="Business question"
                        value={question}
                        onChange={(event) => setQuestion(event.target.value)}
                        className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                      />
                    </label>
                  </>
                ) : null}
              </>
            )}
            <div className="flex justify-end gap-2">
              <Button type="button" onClick={() => setOpen(false)}>
                Close
              </Button>
              {!attachedId ? (
                <Button type="submit" variant="primary">
                  Attach evidence
                </Button>
              ) : null}
            </div>
          </form>
        </div>
      ) : null}
    </div>
  );
}
