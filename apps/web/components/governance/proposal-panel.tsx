"use client";

import { useEffect, useState } from "react";
import {
  approveProposal,
  cancelProposal,
  executeProposal,
  fetchProposal,
  fetchProposalAudit,
  rejectProposal,
  submitProposal,
  validateProposal,
} from "@/lib/governance";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { riskTone, statusTone } from "@/lib/governance";
import type { GovernanceAuditEvent, ProposalDetail } from "@/lib/types";

export function ProposalPanel({
  workspaceId,
  workspaceSlug,
  proposalId,
  canEdit,
  onChanged,
  onClose,
}: {
  workspaceId: string;
  workspaceSlug: string;
  proposalId: string;
  canEdit: boolean;
  onChanged: () => void;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<ProposalDetail | null>(null);
  const [audit, setAudit] = useState<GovernanceAuditEvent[]>([]);
  const [rationale, setRationale] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(null);
    Promise.all([fetchProposal(workspaceId, proposalId), fetchProposalAudit(workspaceId, proposalId)])
      .then(([next, events]) => {
        setDetail(next);
        setAudit(events.events);
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Proposal unavailable."));
  }, [workspaceId, proposalId]);

  async function run(action: () => Promise<ProposalDetail>) {
    setError(null);
    try {
      const next = await action();
      setDetail(next);
      setAudit((await fetchProposalAudit(workspaceId, proposalId)).events);
      onChanged();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Request failed.");
    }
  }

  if (error && !detail) {
    return (
      <aside className="border-l border-[var(--border)] bg-[var(--surface)] p-4 text-sm" aria-label="Proposal detail">
        <p role="alert">{error}</p>
      </aside>
    );
  }
  if (!detail) {
    return (
      <aside className="border-l border-[var(--border)] bg-[var(--surface)] p-4 text-sm text-[var(--muted)]">
        Loading…
      </aside>
    );
  }

  const pending = detail.status === "pending_approval";
  const localExecute = detail.status === "approved" && detail.action_id === "investigation.follow_up" && detail.execution_outcome !== "executed";

  return (
    <aside className="flex h-full min-h-[32rem] w-full flex-col border-l border-[var(--border)] bg-[var(--surface)] lg:max-w-md" aria-label="Proposal detail">
      <div className="flex items-start justify-between gap-3 border-b border-[var(--border)] px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold">{detail.action_name}</h2>
          <p className="mt-1 flex flex-wrap gap-1">
            <Badge tone={statusTone(detail.status)}>{detail.status.replaceAll("_", " ")}</Badge>
            <Badge tone={riskTone(detail.risk)}>{detail.risk}</Badge>
            {detail.demonstration ? <Badge tone="muted">Synthetic</Badge> : null}
          </p>
        </div>
        <Button variant="ghost" onClick={onClose} aria-label="Close proposal">
          Close
        </Button>
      </div>
      <div className="flex-1 space-y-4 overflow-auto px-4 py-4 text-sm">
        {error ? (
          <p role="alert" className="text-[var(--warn)]">
            {error}
          </p>
        ) : null}
        <p>{detail.justification}</p>
        <dl className="grid grid-cols-[7rem_1fr] gap-y-2 text-xs">
          <dt className="text-[var(--muted)]">Origin</dt>
          <dd>{detail.origin.replaceAll("_", " ")}</dd>
          <dt className="text-[var(--muted)]">Requester</dt>
          <dd>{detail.requester_id}</dd>
          <dt className="text-[var(--muted)]">Revision</dt>
          <dd>{detail.revision}</dd>
          <dt className="text-[var(--muted)]">Validation</dt>
          <dd>{detail.validation_outcome.replaceAll("_", " ")}</dd>
          {detail.executed_resource_id ? (
            <>
              <dt className="text-[var(--muted)]">Local record</dt>
              <dd>{detail.executed_resource_id}</dd>
            </>
          ) : null}
        </dl>
        <section>
          <h3 className="text-xs font-medium uppercase tracking-[0.08em] text-[var(--muted)]">Payload</h3>
          <pre className="mt-2 overflow-auto rounded-md bg-[var(--bg)] p-3 text-xs">{JSON.stringify(detail.payload, null, 2)}</pre>
        </section>
        {detail.origin_ref.investigation_id ? (
          <a className="block text-[var(--accent)] hover:underline" href={workspaceHref(workspaceSlug, `investigations/${String(detail.origin_ref.investigation_id)}`)}>
            Open investigation
          </a>
        ) : null}
        <section>
          <h3 className="text-xs font-medium uppercase tracking-[0.08em] text-[var(--muted)]">Policy</h3>
          <ul className="mt-2 space-y-1 text-xs">
            {detail.policy.restrictions.map((item) => (
              <li key={item} className="text-[var(--warn)]">
                {item}
              </li>
            ))}
            {detail.policy.checks.map((item) => (
              <li key={item.code} className={item.passed ? "text-[var(--muted)]" : "text-[var(--warn)]"}>
                {item.detail}
              </li>
            ))}
          </ul>
        </section>
        {detail.validation?.notes?.length ? (
          <ul className="space-y-1 text-xs text-[var(--muted)]">
            {detail.validation.notes.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        ) : null}
        {detail.decision_rationale ? (
          <p>
            <span className="text-[var(--muted)]">Decision · </span>
            {detail.decision_rationale}
          </p>
        ) : null}
        <section>
          <h3 className="text-xs font-medium uppercase tracking-[0.08em] text-[var(--muted)]">Audit</h3>
          <ol className="mt-2 space-y-2">
            {audit.map((item) => (
              <li key={item.id}>
                <p>{item.summary}</p>
                <p className="text-[11px] text-[var(--muted)]">
                  {item.category.replaceAll("_", " ")} · {item.actor_id}
                </p>
              </li>
            ))}
          </ol>
        </section>
      </div>
      {canEdit ? (
        <div className="space-y-2 border-t border-[var(--border)] p-4">
          {pending ? (
            <label className="block text-xs text-[var(--muted)]">
              Decision rationale
              <textarea
                value={rationale}
                onChange={(event) => setRationale(event.target.value)}
                className="mt-1 block min-h-16 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-sm text-[var(--text)]"
              />
            </label>
          ) : null}
          <div className="flex flex-wrap gap-2">
            {detail.status === "draft" ? (
              <>
                <Button onClick={() => void run(() => validateProposal(workspaceId, detail.id))}>Validate</Button>
                <Button variant="primary" onClick={() => void run(() => submitProposal(workspaceId, detail.id))}>
                  Submit
                </Button>
              </>
            ) : null}
            {pending ? (
              <>
                <Button
                  variant="primary"
                  disabled={rationale.trim().length < 3}
                  onClick={() =>
                    void run(() =>
                      approveProposal(workspaceId, detail.id, {
                        rationale,
                        revision: detail.revision,
                        payload_hash: detail.payload_hash,
                      }),
                    )
                  }
                >
                  Approve
                </Button>
                <Button
                  variant="danger"
                  disabled={rationale.trim().length < 3}
                  onClick={() =>
                    void run(() =>
                      rejectProposal(workspaceId, detail.id, {
                        rationale,
                        revision: detail.revision,
                        payload_hash: detail.payload_hash,
                      }),
                    )
                  }
                >
                  Reject
                </Button>
              </>
            ) : null}
            {localExecute ? (
              <Button variant="primary" onClick={() => void run(() => executeProposal(workspaceId, detail.id))}>
                Record follow-up
              </Button>
            ) : null}
            {detail.allowed_transitions.includes("cancelled") ? (
              <Button onClick={() => void run(() => cancelProposal(workspaceId, detail.id))}>Cancel</Button>
            ) : null}
          </div>
        </div>
      ) : null}
    </aside>
  );
}
