"use client";

import { AskAion } from "@/components/ask-aion";
import { AddCaseToReport } from "@/components/intelligence/add-case-to-report";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import {
  addDecision,
  addFinding,
  addFollowUp,
  addHypothesis,
  fetchInvestigation,
  fetchInvestigationContext,
  patchFollowUp,
  patchHypothesis,
  patchInvestigation,
  reportUrl,
  statusTone,
  transitionInvestigation,
} from "@/lib/investigations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ProposeActionButton } from "@/components/governance/propose-dialog";
import { EvidenceInspector } from "@/components/investigations/evidence-inspector";
import type { AgentInvestigationContext, InvestigationDetail } from "@/lib/types";

type Tab = "Overview" | "Evidence" | "Hypotheses" | "Findings" | "Decisions" | "Follow-ups" | "Activity";

const TABS: Tab[] = ["Overview", "Evidence", "Hypotheses", "Findings", "Decisions", "Follow-ups", "Activity"];
const LIFECYCLE = ["open", "investigating", "awaiting_evidence", "resolved", "archived"] as const;

function tabHash(item: Tab): string {
  return item.toLowerCase().replaceAll(" ", "-");
}

function tabFromHash(hash: string): Tab | null {
  const raw = hash.replace(/^#/, "");
  return TABS.find((item) => tabHash(item) === raw) ?? null;
}

export function InvestigationWorkspace({ investigationId }: { investigationId: string }) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";
  const [detail, setDetail] = useState<InvestigationDetail | null>(null);
  const [context, setContext] = useState<AgentInvestigationContext | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("Overview");
  const [selectedEvidence, setSelectedEvidence] = useState<string | null>(null);

  useEffect(() => {
    const apply = () => {
      const next = tabFromHash(window.location.hash);
      if (next) setTab(next);
    };
    apply();
    window.addEventListener("hashchange", apply);
    return () => window.removeEventListener("hashchange", apply);
  }, []);

  function selectTab(item: Tab) {
    setTab(item);
    const hash = tabHash(item);
    if (window.location.hash.replace(/^#/, "") !== hash) {
      window.history.replaceState(null, "", `#${hash}`);
    }
  }

  const load = useCallback(async () => {
    if (!workspace) return;
    const payload = await fetchInvestigation(workspace.id, investigationId);
    setDetail(payload);
    setSelectedEvidence((current) => current ?? payload.evidence[0]?.id ?? null);
    setContext(await fetchInvestigationContext(workspace.id, investigationId));
  }, [workspace, investigationId]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Investigation unavailable."));
  }, [load]);

  const selected = useMemo(
    () => detail?.evidence.find((item) => item.id === selectedEvidence) ?? null,
    [detail, selectedEvidence],
  );

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!detail) return <p className="text-sm text-[var(--muted)]">Opening investigation…</p>;

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <AgentScreenSync
        module="investigations"
        attachment={{
          resource_type: "investigation",
          investigation_id: detail.id,
          resource_id: detail.id,
          label: detail.title,
        }}
      />
      <div className="space-y-4">
        <p className="text-[11px] tracking-wide text-[var(--muted)]">
          <Link href={workspaceHref(workspace.slug, "investigations")} className="hover:underline">
            Investigations
          </Link>
          {" / "}
          {detail.reference}
        </p>
        <header className="space-y-2 border-b border-[var(--border)] pb-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-lg font-semibold tracking-tight">{detail.title}</h1>
              <p className="mt-2 max-w-3xl text-sm text-[var(--muted)]">{detail.business_question}</p>
            </div>
            <div className="flex flex-wrap gap-1">
              <Badge tone={statusTone(detail.status)}>{detail.status.replaceAll("_", " ")}</Badge>
              {detail.demonstration ? <Badge tone="warn">Synthetic</Badge> : null}
            </div>
          </div>
          {canEdit ? (
            <div className="flex flex-wrap items-center gap-2">
              <label className="text-xs text-[var(--muted)]">
                Lifecycle
                <select
                  aria-label="Investigation lifecycle"
                  className="ml-2 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
                  value={detail.status}
                  onChange={(event) => {
                    const status = event.target.value;
                    if (status === detail.status) return;
                    void transitionInvestigation(workspace.id, detail.id, { status })
                      .then(setDetail)
                      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Transition failed."));
                  }}
                >
                  {LIFECYCLE.map((item) => (
                    <option key={item} value={item}>
                      {item.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              </label>
              <a className="text-sm text-[var(--accent)] hover:underline" href={reportUrl(workspace.id, detail.id, "markdown")}>
                Export Markdown
              </a>
              <a className="text-sm text-[var(--accent)] hover:underline" href={reportUrl(workspace.id, detail.id, "json")}>
                Export JSON
              </a>
              <AskAion
                label="Summarise with Aion"
                prompt="Summarise the evidence in this investigation. Say what it supports, what is missing and what a person could decide next."
              />
              <AddCaseToReport workspaceId={workspace.id} investigationId={detail.id} title={detail.title} />
              <ProposeActionButton
                label="Propose follow-up"
                actionId="investigation.follow_up"
                payload={{
                  investigation_id: detail.id,
                  description: `Follow up on ${detail.title}`,
                }}
                origin={{ kind: "investigation", investigation_id: detail.id }}
                justification={`Investigation ${detail.reference} requires a governed follow-up.`}
              />
            </div>
          ) : (
            <div className="flex gap-3">
              <a className="text-sm text-[var(--accent)] hover:underline" href={reportUrl(workspace.id, detail.id, "markdown")}>
                Export Markdown
              </a>
            </div>
          )}
        </header>
        <div className="flex flex-wrap gap-2">
          {TABS.map((item) => (
            <Button key={item} variant={tab === item ? "primary" : "secondary"} onClick={() => selectTab(item)}>
              {item}
            </Button>
          ))}
        </div>

        {tab === "Overview" ? (
          <section className="space-y-4">
            <p className="text-sm leading-6">{detail.description}</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Note title="Outcome" body={detail.outcome_statement} />
              <Note title="Limitations" body={detail.limitations} />
            </div>
            {detail.no_decision_reason ? <Note title="Why no decision" body={detail.no_decision_reason} /> : null}
            {canEdit ? <OutcomeForm workspaceId={workspace.id} investigation={detail} onSaved={setDetail} /> : null}
            {selected ? <EvidenceInspector item={selected} workspaceSlug={workspace.slug} /> : null}
          </section>
        ) : null}

        {tab === "Evidence" ? (
          <section className="grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
            <ul className="space-y-1">
              {detail.evidence.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedEvidence(item.id)}
                    className={`w-full rounded-md border px-3 py-2 text-left text-sm ${
                      selectedEvidence === item.id ? "border-[var(--accent-border)] bg-[var(--accent-bg)]" : "border-[var(--border)]"
                    }`}
                  >
                    <span className="block font-medium">{item.title}</span>
                    <span className="text-[11px] text-[var(--muted)]">
                      {item.kind.replaceAll("_", " ")} · {item.user_provided ? "user provided" : item.provenance.replaceAll("_", " ")}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            {selected ? <EvidenceInspector item={selected} workspaceSlug={workspace.slug} /> : <p className="text-sm text-[var(--muted)]">No evidence attached yet.</p>}
          </section>
        ) : null}

        {tab === "Hypotheses" ? (
          <section className="space-y-3">
            <p className="text-sm text-[var(--muted)]">
              A supported hypothesis is not established causality. Demonstration hypotheses are labelled.
            </p>
            {detail.hypotheses.map((item) => (
              <article key={item.id} className="rounded-md border border-[var(--border)] p-3">
                <div className="flex flex-wrap gap-1">
                  <Badge tone={statusTone(item.status)}>{item.status.replaceAll("_", " ")}</Badge>
                  {item.demonstration ? <Badge tone="warn">Demonstration</Badge> : null}
                </div>
                <p className="mt-2 text-sm">{item.statement}</p>
                <p className="mt-1 text-xs text-[var(--muted)]">
                  Supporting {item.supporting_evidence_ids.length} · Contradicting {item.contradicting_evidence_ids.length}
                </p>
                {canEdit ? (
                  <select
                    aria-label="Hypothesis status"
                    className="mt-2 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 text-sm"
                    value={item.status}
                    onChange={(event) =>
                      void patchHypothesis(workspace.id, detail.id, item.id, { status: event.target.value }).then(() => load())
                    }
                  >
                    {["proposed", "under_evaluation", "supported", "contradicted", "inconclusive"].map((status) => (
                      <option key={status} value={status}>
                        {status.replaceAll("_", " ")}
                      </option>
                    ))}
                  </select>
                ) : null}
              </article>
            ))}
            {canEdit ? <HypothesisForm workspaceId={workspace.id} investigationId={detail.id} evidenceIds={detail.evidence.map((item) => item.id)} onSaved={load} /> : null}
          </section>
        ) : null}

        {tab === "Findings" ? (
          <section className="space-y-3">
            {detail.findings.map((item) => (
              <article key={item.id} className="rounded-md border border-[var(--border)] p-3">
                <div className="flex flex-wrap gap-1">
                  <Badge>{item.assessment.replaceAll("_", " ")}</Badge>
                  {item.demonstration ? <Badge tone="warn">Demonstration</Badge> : null}
                </div>
                <p className="mt-2 text-sm">{item.statement}</p>
                {item.limitations ? <p className="mt-2 text-xs text-[var(--muted)]">{item.limitations}</p> : null}
                <p className="mt-1 text-xs text-[var(--muted)]">
                  {item.created_by} · {item.evidence_ids.length} evidence refs
                </p>
              </article>
            ))}
            {canEdit ? <FindingForm workspaceId={workspace.id} investigationId={detail.id} evidenceIds={detail.evidence.map((item) => item.id)} onSaved={load} /> : null}
          </section>
        ) : null}

        {tab === "Decisions" ? (
          <section className="space-y-3">
            <p className="text-sm text-[var(--muted)]">
              A recorded decision is an application record. It does not approve or execute an external action.
            </p>
            {detail.decisions.map((item) => (
              <article key={item.id} className="rounded-md border border-[var(--border)] p-3">
                <div className="flex flex-wrap gap-1">
                  <Badge tone={statusTone(item.status)}>{item.status}</Badge>
                  {item.demonstration ? <Badge tone="warn">Demonstration</Badge> : null}
                </div>
                <p className="mt-2 text-sm font-medium">{item.statement}</p>
                {item.rationale ? <p className="mt-1 text-sm text-[var(--muted)]">{item.rationale}</p> : null}
                {item.uncertainty ? <p className="mt-1 text-xs text-[var(--muted)]">{item.uncertainty}</p> : null}
              </article>
            ))}
            {canEdit ? <DecisionForm workspaceId={workspace.id} investigationId={detail.id} evidenceIds={detail.evidence.map((item) => item.id)} decisions={detail.decisions} onSaved={load} /> : null}
          </section>
        ) : null}

        {tab === "Follow-ups" ? (
          <section className="space-y-3">
            {detail.follow_ups.map((item) => (
              <article key={item.id} className="flex flex-wrap items-start justify-between gap-2 rounded-md border border-[var(--border)] p-3">
                <div>
                  <Badge tone={statusTone(item.status)}>{item.status}</Badge>
                  {item.demonstration ? <Badge className="ml-1" tone="warn">Demonstration</Badge> : null}
                  <p className="mt-2 text-sm">{item.description}</p>
                </div>
                {canEdit ? (
                  <Button
                    onClick={() =>
                      void patchFollowUp(workspace.id, detail.id, item.id, {
                        status: item.status === "complete" ? "open" : "complete",
                      }).then(() => load())
                    }
                  >
                    {item.status === "complete" ? "Reopen" : "Mark complete"}
                  </Button>
                ) : null}
              </article>
            ))}
            {canEdit ? <FollowUpForm workspaceId={workspace.id} investigationId={detail.id} onSaved={load} /> : null}
          </section>
        ) : null}

        {tab === "Activity" ? (
          <ol className="space-y-2 border-l border-[var(--border)] pl-4">
            {detail.activity.map((item) => (
              <li key={item.id}>
                <p className="text-sm">{item.summary}</p>
                <p className="text-[11px] text-[var(--muted)]">
                  {item.event_type.replaceAll("_", " ")} · {item.actor} · {item.created_at}
                </p>
              </li>
            ))}
          </ol>
        ) : null}
      </div>
      <aside className="space-y-3 text-sm">
        <h2 className="text-sm font-semibold">Context</h2>
        <p className="text-xs text-[var(--muted)]">Aion Agent is not configured. Context is assembled for a future Foundry session.</p>
        {context ? (
          <dl className="space-y-2 text-xs">
            <div>
              <dt className="uppercase tracking-wide text-[var(--muted)]">Agent</dt>
              <dd>{context.agent_status}</dd>
            </div>
            <div>
              <dt className="uppercase tracking-wide text-[var(--muted)]">Revisions</dt>
              <dd>{context.ontology_revision_references.length || "None pinned"}</dd>
            </div>
            <div>
              <dt className="uppercase tracking-wide text-[var(--muted)]">Evidence refs</dt>
              <dd>{context.evidence_references.length}</dd>
            </div>
          </dl>
        ) : null}
        {detail.limitations ? <p className="text-xs text-[var(--muted)]">{detail.limitations}</p> : null}
      </aside>
    </div>
  );
}

function Note({ title, body }: { title: string; body: string | null }) {
  return (
    <article className="rounded-md border border-[var(--border)] p-3">
      <h3 className="text-xs font-medium tracking-wide text-[var(--muted)]">{title}</h3>
      <p className="mt-1 text-sm">{body || "Not recorded."}</p>
    </article>
  );
}

function OutcomeForm({
  workspaceId,
  investigation,
  onSaved,
}: {
  workspaceId: string;
  investigation: InvestigationDetail;
  onSaved: (detail: InvestigationDetail) => void;
}) {
  const [outcome, setOutcome] = useState(investigation.outcome_statement ?? "");
  const [limitations, setLimitations] = useState(investigation.limitations ?? "");
  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault();
        void patchInvestigation(workspaceId, investigation.id, {
          outcome_statement: outcome,
          limitations,
        }).then(onSaved);
      }}
    >
      <label className="block text-xs">
        Outcome
        <textarea
          aria-label="Outcome"
          value={outcome}
          onChange={(event) => setOutcome(event.target.value)}
          className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
        />
      </label>
      <label className="block text-xs">
        Limitations
        <textarea
          aria-label="Limitations"
          value={limitations}
          onChange={(event) => setLimitations(event.target.value)}
          className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
        />
      </label>
      <Button type="submit">Save outcome</Button>
    </form>
  );
}

function HypothesisForm({
  workspaceId,
  investigationId,
  evidenceIds,
  onSaved,
}: {
  workspaceId: string;
  investigationId: string;
  evidenceIds: string[];
  onSaved: () => Promise<void>;
}) {
  const [statement, setStatement] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    await addHypothesis(workspaceId, investigationId, {
      statement,
      supporting_evidence_ids: evidenceIds.slice(0, 4),
    });
    setStatement("");
    await onSaved();
  }
  return (
    <form onSubmit={(event) => void submit(event)} className="space-y-2 rounded-md border border-dashed border-[var(--border)] p-3">
      <label className="block text-xs">
        Hypothesis
        <textarea
          required
          aria-label="Hypothesis statement"
          value={statement}
          onChange={(event) => setStatement(event.target.value)}
          className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
        />
      </label>
      <Button type="submit" variant="primary">
        Record hypothesis
      </Button>
    </form>
  );
}

function FindingForm({
  workspaceId,
  investigationId,
  evidenceIds,
  onSaved,
}: {
  workspaceId: string;
  investigationId: string;
  evidenceIds: string[];
  onSaved: () => Promise<void>;
}) {
  const [statement, setStatement] = useState("");
  const [limitations, setLimitations] = useState("");
  const [assessment, setAssessment] = useState("interpretation");
  async function submit(event: FormEvent) {
    event.preventDefault();
    await addFinding(workspaceId, investigationId, {
      statement,
      limitations,
      assessment,
      evidence_ids: assessment === "observed_fact" ? evidenceIds : evidenceIds.slice(0, 2),
    });
    setStatement("");
    await onSaved();
  }
  return (
    <form onSubmit={(event) => void submit(event)} className="space-y-2 rounded-md border border-dashed border-[var(--border)] p-3">
      <label className="block text-xs">
        Finding
        <textarea required aria-label="Finding statement" value={statement} onChange={(event) => setStatement(event.target.value)} className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5" />
      </label>
      <label className="block text-xs">
        Limitations
        <textarea aria-label="Finding limitations" value={limitations} onChange={(event) => setLimitations(event.target.value)} className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5" />
      </label>
      <label className="block text-xs">
        Assessment
        <select aria-label="Finding assessment" value={assessment} onChange={(event) => setAssessment(event.target.value)} className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5">
          <option value="observed_fact">Observed fact</option>
          <option value="interpretation">Interpretation</option>
          <option value="unverified_assumption">Unverified assumption</option>
          <option value="missing_evidence">Missing evidence</option>
        </select>
      </label>
      <Button type="submit" variant="primary">
        Record finding
      </Button>
    </form>
  );
}

function DecisionForm({
  workspaceId,
  investigationId,
  evidenceIds,
  decisions,
  onSaved,
}: {
  workspaceId: string;
  investigationId: string;
  evidenceIds: string[];
  decisions: InvestigationDetail["decisions"];
  onSaved: () => Promise<void>;
}) {
  const [statement, setStatement] = useState("");
  const [rationale, setRationale] = useState("");
  const [supersedes, setSupersedes] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    await addDecision(workspaceId, investigationId, {
      statement,
      rationale,
      evidence_ids: evidenceIds.slice(0, 4),
      status: "recorded",
      supersedes_id: supersedes || undefined,
    });
    setStatement("");
    await onSaved();
  }
  return (
    <form onSubmit={(event) => void submit(event)} className="space-y-2 rounded-md border border-dashed border-[var(--border)] p-3">
      <label className="block text-xs">
        Decision
        <textarea required aria-label="Decision statement" value={statement} onChange={(event) => setStatement(event.target.value)} className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5" />
      </label>
      <label className="block text-xs">
        Rationale
        <textarea aria-label="Decision rationale" value={rationale} onChange={(event) => setRationale(event.target.value)} className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5" />
      </label>
      {decisions.length ? (
        <label className="block text-xs">
          Supersede
          <select aria-label="Supersede decision" value={supersedes} onChange={(event) => setSupersedes(event.target.value)} className="mt-1 block w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5">
            <option value="">None</option>
            {decisions.filter((item) => item.status !== "superseded").map((item) => (
              <option key={item.id} value={item.id}>
                {item.statement.slice(0, 80)}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <Button type="submit" variant="primary">
        Record decision
      </Button>
    </form>
  );
}

function FollowUpForm({
  workspaceId,
  investigationId,
  onSaved,
}: {
  workspaceId: string;
  investigationId: string;
  onSaved: () => Promise<void>;
}) {
  const [description, setDescription] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    await addFollowUp(workspaceId, investigationId, { description });
    setDescription("");
    await onSaved();
  }
  return (
    <form onSubmit={(event) => void submit(event)} className="flex gap-2">
      <input
        required
        aria-label="Follow-up description"
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        className="flex-1 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
      />
      <Button type="submit">Add follow-up</Button>
    </form>
  );
}
