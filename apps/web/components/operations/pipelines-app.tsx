"use client";

import { AskAion } from "@/components/ask-aion";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import {
  fetchObservations,
  fetchObservedRuns,
  fetchOpsOverview,
  fetchPipeline,
  fetchPipelineRuns,
  fetchPipelines,
  fetchRun,
  formatUnknown,
  provenanceLabel,
  provenanceTone,
  refreshObservedRuns,
  statusTone,
} from "@/lib/operations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ProposeActionButton } from "@/components/governance/propose-dialog";
import { PageHeader } from "@/components/ui/page-header";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import { OpsGraph } from "@/components/operations/ops-graph";
import type {
  ObservedRuns,
  OperationsOverview,
  OpsObservation,
  PipelineDetail,
  PipelineRunDetail,
  PipelineRunSummary,
  PipelineSummary,
} from "@/lib/types";

type Tab = "Overview" | "Catalog" | "Topology";

export function PipelinesApp({ route }: { route: string }) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const rest = route.replace(/^data\/pipelines\/?/, "");
  const selectedId = rest || null;
  const [tab, setTab] = useState<Tab>(selectedId ? "Catalog" : "Overview");
  const [overview, setOverview] = useState<OperationsOverview | null>(null);
  const [pipelines, setPipelines] = useState<PipelineSummary[]>([]);
  const [detail, setDetail] = useState<PipelineDetail | null>(null);
  const [runs, setRuns] = useState<PipelineRunSummary[]>([]);
  const [run, setRun] = useState<PipelineRunDetail | null>(null);
  const [observations, setObservations] = useState<OpsObservation[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!workspace) return;
    const [ov, catalog, obs] = await Promise.all([
      fetchOpsOverview(workspace.id),
      fetchPipelines(workspace.id),
      fetchObservations(workspace.id),
    ]);
    setOverview(ov);
    setPipelines(catalog.pipelines);
    setObservations(obs.observations);
    const pipelineId =
      selectedId ??
      catalog.pipelines.find((item) => item.latest_run_id)?.id ??
      catalog.pipelines[0]?.id;
    if (!pipelineId) {
      setDetail(null);
      return;
    }
    const [pipe, pipeRuns] = await Promise.all([
      fetchPipeline(workspace.id, pipelineId),
      fetchPipelineRuns(workspace.id, pipelineId),
    ]);
    setDetail(pipe);
    setRuns(pipeRuns.runs);
    if (pipeRuns.runs[0]) {
      setRun(await fetchRun(workspace.id, pipeRuns.runs[0].id));
    } else {
      setRun(null);
    }
  }, [workspace, selectedId]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Operations unavailable."));
  }, [load]);

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!overview) return <p className="text-sm text-[var(--muted)]">Loading pipelines…</p>;

  return (
    <div className="space-y-5">
      <AgentScreenSync
        module="data.pipelines"
        attachment={
          selectedId
            ? { resource_type: "pipeline", pipeline_id: selectedId, resource_id: selectedId, label: detail?.name }
            : null
        }
      />
      <PageHeader
        title="Pipelines"
        actions={<AskAion prompt="Explain the most recent pipeline failure. Say what is recorded, what is historical and what is unknown." />}
      />
      <div className="flex flex-wrap gap-2">
        {(["Overview", "Catalog", "Topology"] as const).map((item) => (
          <Button key={item} variant={tab === item ? "primary" : "secondary"} onClick={() => setTab(item)}>
            {item}
          </Button>
        ))}
        <Link href={workspaceHref(workspace.slug, "data/quality")} className="text-sm text-[var(--accent)] hover:underline">
          Data Quality
        </Link>
      </div>
      {tab === "Overview" ? (
        <section className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-4">
            <Stat label="Registered pipelines" value={overview.pipelines} />
            <Stat label="Runs with evidence" value={overview.runs_with_evidence} />
            <Stat label="Failed quality rules" value={overview.quality_failed_rules} />
            <Stat label="Azure live telemetry" value={overview.azure_live ? "Connected" : "Not connected"} />
          </div>
          <ObservedRunsSection
            key={workspace.id}
            workspaceId={workspace.id}
            workspaceSlug={workspace.slug}
            canEdit={workspace.role === "owner" || workspace.role === "editor"}
            onRefreshed={() => void load().catch(() => undefined)}
          />
          <h2 className="text-sm font-semibold">Documented evidence</h2>
          {overview.provenance_notes.map((note) => (
            <p key={note} className="text-sm text-[var(--muted)]">
              {note}
            </p>
          ))}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
                <tr>
                  <th className="py-2">Pipeline</th>
                  <th>Provider</th>
                  <th>Provenance</th>
                  <th>Latest evidence</th>
                </tr>
              </thead>
              <tbody>
                {pipelines.map((item) => (
                  <tr key={item.id} className="border-t border-[var(--border)]">
                    <td className="py-2">
                      <Link
                        href={workspaceHref(workspace.slug, `data/pipelines/${item.id}`)}
                        className="font-medium hover:underline"
                      >
                        {item.name}
                      </Link>
                    </td>
                    <td className="text-[var(--muted)]">{item.provider_kind.replaceAll("_", " ")}</td>
                    <td>
                      <Badge tone={provenanceTone(item.provenance.provenance)}>
                        {provenanceLabel(item.provenance.provenance)}
                      </Badge>
                    </td>
                    <td>
                      <Badge tone={statusTone(item.latest_run_status ?? "none")}>
                        {item.latest_run_status ?? "No run evidence"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
      {tab === "Catalog" && detail ? (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              {pipelines.map((item) => (
                <Link key={item.id} href={workspaceHref(workspace.slug, `data/pipelines/${item.id}`)}>
                  <Button variant={item.id === detail.id ? "primary" : "secondary"}>{item.name}</Button>
                </Link>
              ))}
            </div>
            <section className="rounded-lg border border-[var(--border)] p-4">
              <div className="flex flex-wrap gap-2">
                <Badge>{detail.category.replaceAll("_", " ")}</Badge>
                <Badge tone={provenanceTone(detail.provenance.provenance)}>
                  {provenanceLabel(detail.provenance.provenance)}
                </Badge>
                <Badge tone="muted">{detail.provider_availability.replaceAll("_", " ")}</Badge>
              </div>
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold">{detail.name}</h2>
                <ProposeActionButton
                  label="Propose rerun"
                  actionId="pipeline.rerun_request"
                  payload={{ pipeline_id: detail.id, reason: `Request a governed rerun of ${detail.name}.` }}
                  origin={{ kind: "user", pipeline_id: detail.id }}
                  justification="Record a pipeline rerun request. Cortex Aion will not start Azure jobs."
                />
              </div>
              <p className="mt-1 text-sm text-[var(--muted)]">{detail.description}</p>
              {detail.external_reference ? (
                <p className="mt-2 font-mono text-xs text-[var(--muted)]">{detail.external_reference}</p>
              ) : null}
              <p className="mt-3 text-xs uppercase tracking-wide text-[var(--muted)]">Outputs</p>
              <ul className="mt-1 text-sm">
                {detail.output_assets.map((asset) => (
                  <li key={`${asset.name}-${asset.slug ?? ""}`}>{asset.name}</li>
                ))}
              </ul>
            </section>
            <section>
              <h3 className="text-sm font-semibold">Run evidence</h3>
              {runs.length === 0 ? (
                <p className="mt-2 text-sm text-[var(--muted)]">No run evidence is registered for this pipeline.</p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {runs.map((item) => (
                    <li key={item.id}>
                      <Button
                        variant={run?.id === item.id ? "primary" : "secondary"}
                        onClick={() =>
                          void fetchRun(workspace.id, item.id).then(setRun).catch((err: unknown) => {
                            setError(err instanceof ApiError ? err.message : "Run unavailable.");
                          })
                        }
                      >
                        {item.run_key} · {item.status}
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
              {run ? <RunInspector run={run} /> : null}
            </section>
          </div>
          <aside className="space-y-3 text-sm">
            <h3 className="text-sm font-semibold">Observations</h3>
            {observations
              .filter((item) => item.provenance === "historical_documented" || detail.workspace_id)
              .slice(0, 8)
              .map((item) => (
                <article key={item.id} className="rounded-md border border-[var(--border)] p-3">
                  <p className="font-medium">{item.title}</p>
                  <p className="text-[11px] text-[var(--muted)]">{provenanceLabel(item.provenance)}</p>
                  <p className="mt-1 text-[var(--muted)]">{item.description}</p>
                  {item.value?.value != null ? (
                    <p className="mt-1 font-mono text-xs">
                      {String(item.value.value)}
                      {item.value.denominator != null ? ` / ${String(item.value.denominator)}` : ""}
                    </p>
                  ) : null}
                </article>
              ))}
          </aside>
        </div>
      ) : null}
      {tab === "Topology" && detail ? (
        <section className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {pipelines.map((item) => (
              <Link key={item.id} href={workspaceHref(workspace.slug, `data/pipelines/${item.id}`)}>
                <Button variant={item.id === detail.id ? "primary" : "secondary"}>{item.name}</Button>
              </Link>
            ))}
          </div>
          <p className="text-sm text-[var(--muted)]">
            Topology is the documented definition. Stage colours below come from a selected run, not from the graph
            existing.
          </p>
          <OpsGraph
            nodes={detail.topology.nodes.map((node) => {
              const stage = run?.stages.find((item) => item.node_id === node.id);
              return {
                id: node.id,
                label: node.label,
                kind: node.kind,
                status: stage?.status ?? "documented",
              };
            })}
            edges={detail.topology.edges.map((edge) => ({
              id: edge.id,
              source: edge.source,
              target: edge.target,
              label: edge.dependency_type.replaceAll("_", " "),
              tone: "declared" as const,
            }))}
            selectedId={null}
            onSelect={() => undefined}
          />
          {run ? (
            <ul className="grid gap-2 sm:grid-cols-2">
              {run.stages.map((stage) => (
                <li key={stage.node_id} className="rounded-md border border-[var(--border)] px-3 py-2 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span>{stage.label}</span>
                    <Badge tone={statusTone(stage.status)}>{stage.status}</Badge>
                  </div>
                  {stage.notes ? <p className="mt-1 text-xs text-[var(--muted)]">{stage.notes}</p> : null}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-[var(--muted)]">No run is selected, so stage outcomes remain unknown.</p>
          )}
          {detail.topology.notes.map((note) => (
            <p key={note} className="text-xs text-[var(--muted)]">
              {note}
            </p>
          ))}
        </section>
      ) : null}
    </div>
  );
}

function ObservedRunsSection({
  workspaceId,
  workspaceSlug,
  canEdit,
  onRefreshed,
}: {
  workspaceId: string;
  workspaceSlug: string;
  canEdit: boolean;
  onRefreshed: () => void;
}) {
  const [observed, setObserved] = useState<ObservedRuns | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchObservedRuns(workspaceId)
      .then(setObserved)
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Observed runs are unavailable."));
  }, [workspaceId]);

  async function refresh() {
    setBusy(true);
    setError(null);
    try {
      setObserved(await refreshObservedRuns(workspaceId));
      onRefreshed();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "The provider could not be checked.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-3 rounded-lg border border-[var(--border)] p-4" data-testid="observed-runs">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold">Runs reported by providers</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Last answers from connected providers. Checking reads run history and never starts a pipeline.
          </p>
        </div>
        {canEdit && observed?.sources.length ? (
          <Button disabled={busy} onClick={() => void refresh()}>
            {busy ? "Checking…" : "Check for runs"}
          </Button>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-sm text-[var(--warn)]">
          {error}
        </p>
      ) : null}
      {observed && !observed.sources.length ? (
        <p className="text-sm text-[var(--muted)]">
          No connection in this workspace may observe pipelines.{" "}
          <Link href={workspaceHref(workspaceSlug, "data/connections")} className="text-[var(--accent)] hover:underline">
            Open Integration Hub
          </Link>
        </p>
      ) : null}
      {observed?.sources.map((item) => (
        <div key={item.connection_id} className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-medium">{item.name}</span>
          <Badge tone={statusTone(item.state)}>{item.state.replaceAll("_", " ")}</Badge>
          <Badge tone={provenanceTone(item.provenance)}>{provenanceLabel(item.provenance)}</Badge>
          <span className="text-xs text-[var(--muted)]">
            {item.last_observed_at ? `Checked ${item.last_observed_at.slice(0, 16).replace("T", " ")} UTC` : "Never checked"}
            {item.state !== "verified" && item.message ? ` · ${item.message}` : ""}
          </span>
        </div>
      ))}
      {observed?.runs.length ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
              <tr>
                <th className="py-2">Pipeline</th>
                <th>Status</th>
                <th>Started</th>
                <th>Duration</th>
                <th>Source</th>
                <th>
                  <span className="sr-only">Evidence</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {observed.runs.map((item) => (
                <tr key={item.observation_id} className="border-t border-[var(--border)]">
                  <td className="py-2 pr-3">
                    <p className="font-medium">{item.pipeline_name}</p>
                    <p className="font-mono text-[11px] text-[var(--muted)]">{item.run_id}</p>
                  </td>
                  <td className="pr-3">
                    <Badge tone={statusTone(item.status)}>{item.status}</Badge>
                    {item.error ? <p className="text-[11px] text-[var(--muted)]">{item.error}</p> : null}
                  </td>
                  <td className="pr-3">{item.started_at ? item.started_at.slice(0, 16).replace("T", " ") : "Unknown"}</td>
                  <td className="pr-3">{item.duration_ms == null ? "Unknown" : `${Math.round(item.duration_ms / 1000)} s`}</td>
                  <td className="pr-3">
                    <Badge tone={provenanceTone(item.provenance)}>{provenanceLabel(item.provenance)}</Badge>
                  </td>
                  <td>
                    <AttachToInvestigation
                      payload={{ kind: "operational_observation", resource_id: item.observation_id, title: item.pipeline_name }}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : observed?.sources.length ? (
        <p className="text-sm text-[var(--muted)]">No runs have been reported yet.</p>
      ) : null}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-[var(--border)] p-3">
      <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-lg font-semibold">{value}</p>
    </div>
  );
}

function RunInspector({ run }: { run: PipelineRunDetail }) {
  return (
    <section className="mt-4 space-y-2 rounded-lg border border-[var(--border)] p-4 text-sm">
      <div className="flex flex-wrap gap-2">
        <Badge tone={statusTone(run.status)}>{run.status}</Badge>
        <Badge tone={provenanceTone(run.provenance.provenance)}>{provenanceLabel(run.provenance.provenance)}</Badge>
        <AttachToInvestigation payload={{ kind: "pipeline_run", run_id: run.id, title: run.run_key }} />
      </div>
      <p className="font-medium">{run.run_key}</p>
      <dl className="grid gap-2 sm:grid-cols-2">
        <div>
          <dt className="text-[11px] uppercase text-[var(--muted)]">Started</dt>
          <dd>{formatUnknown(run.started_at)}</dd>
        </div>
        <div>
          <dt className="text-[11px] uppercase text-[var(--muted)]">Completed</dt>
          <dd>{formatUnknown(run.completed_at)}</dd>
        </div>
        <div>
          <dt className="text-[11px] uppercase text-[var(--muted)]">Duration</dt>
          <dd>{run.duration_ms == null ? "Unknown" : `${run.duration_ms} ms`}</dd>
        </div>
        <div>
          <dt className="text-[11px] uppercase text-[var(--muted)]">Source</dt>
          <dd className="font-mono text-xs">{formatUnknown(run.source_reference)}</dd>
        </div>
      </dl>
      {Object.keys(run.output_stats).length > 0 ? (
        <pre className="overflow-auto rounded bg-[var(--surface-2)] p-2 font-mono text-xs">
          {JSON.stringify(run.output_stats, null, 2)}
        </pre>
      ) : null}
      {run.limitations.map((item) => (
        <p key={item} className="text-xs text-[var(--muted)]">
          {item}
        </p>
      ))}
    </section>
  );
}
