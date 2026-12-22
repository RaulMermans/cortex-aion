"use client";

import { AskAion } from "@/components/ask-aion";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import {
  acknowledgeAlert,
  fetchAlerts,
  fetchFreshness,
  fetchLineage,
  fetchOpsProviders,
  fetchQuality,
  provenanceLabel,
  provenanceTone,
  statusTone,
} from "@/lib/operations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import { OpsGraph } from "@/components/operations/ops-graph";
import type {
  FreshnessStatus,
  LineageGraph,
  OperationalAlert,
  ProviderHealthItem,
  QualityOverview,
} from "@/lib/types";

type Tab = "Overview" | "Contracts" | "Quarantine" | "Freshness" | "Alerts" | "Lineage" | "Providers";

export function QualityApp({ route }: { route: string }) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const initial: Tab = route.includes("lineage") ? "Lineage" : "Overview";
  const [tab, setTab] = useState<Tab>(initial);
  const [quality, setQuality] = useState<QualityOverview | null>(null);
  const [freshness, setFreshness] = useState<FreshnessStatus[]>([]);
  const [alerts, setAlerts] = useState<OperationalAlert[]>([]);
  const [lineage, setLineage] = useState<LineageGraph | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [providers, setProviders] = useState<ProviderHealthItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";

  const load = useCallback(async () => {
    if (!workspace) return;
    const [q, f, a, l, p] = await Promise.all([
      fetchQuality(workspace.id),
      fetchFreshness(workspace.id),
      fetchAlerts(workspace.id),
      fetchLineage(workspace.id),
      fetchOpsProviders(workspace.id),
    ]);
    setQuality(q);
    setFreshness(f.datasets);
    setAlerts(a.alerts);
    setLineage(l);
    setProviders(p.providers);
  }, [workspace]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Quality center unavailable."));
  }, [load]);

  useEffect(() => {
    if (!workspace || !selected) return;
    fetchLineage(workspace.id, selected)
      .then(setLineage)
      .catch(() => undefined);
  }, [workspace, selected]);

  const selectedNode = useMemo(
    () => lineage?.nodes.find((item) => item.id === (selected ?? lineage.selected_id)),
    [lineage, selected],
  );

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!quality || !lineage) return <p className="text-sm text-[var(--muted)]">Loading quality center…</p>;

  return (
    <div className="space-y-5">
      <AgentScreenSync
        module="data.quality"
        attachment={
          quality.rules[0]
            ? {
                resource_type: "quality_contract",
                resource_id: quality.rules[0].contract_id,
                label: quality.rules[0].contract_name,
              }
            : null
        }
      />
      <PageHeader
        title="Data Quality"
        actions={<AskAion prompt="Which datasets have quality issues now, and which business metrics could they affect?" />}
      />
      <div className="flex flex-wrap gap-2">
        {(["Overview", "Contracts", "Quarantine", "Freshness", "Alerts", "Lineage", "Providers"] as const).map((item) => (
          <Button key={item} variant={tab === item ? "primary" : "secondary"} onClick={() => setTab(item)}>
            {item}
          </Button>
        ))}
        <Link href={workspaceHref(workspace.slug, "data/pipelines")} className="text-sm text-[var(--accent)] hover:underline">
          Pipelines
        </Link>
      </div>

      {tab === "Overview" ? (
        <section className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <Stat label="Datasets" value={`${quality.datasets_with_profiles} / ${quality.datasets_total}`} hint={quality.denominators.datasets_with_profiles} />
            <Stat label="Without profiles" value={quality.datasets_without_profiles} />
            <Stat label="Contracts" value={quality.contracts_defined} hint={quality.denominators.contracts_defined} />
            <Stat label="Failed rules" value={`${quality.rules_failed} / ${quality.rules_evaluated + quality.rules_not_evaluated}`} hint={quality.denominators.rules_failed} />
            <Stat label="Not evaluated" value={quality.rules_not_evaluated} hint={quality.denominators.rules_not_evaluated} />
          </div>
          {quality.connected_sources.length ? (
            <div className="overflow-x-auto" data-testid="connected-sources">
              <h2 className="text-sm font-semibold">Connected sources</h2>
              <table className="mt-2 w-full min-w-[640px] text-left text-sm">
                <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
                  <tr>
                    <th className="py-2">Dataset</th>
                    <th>State</th>
                    <th>Source version</th>
                    <th>Data through</th>
                    <th>Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {quality.connected_sources.map((item) => (
                    <tr key={item.dataset_id} className="border-t border-[var(--border)]">
                      <td className="py-2 pr-3">
                        <Link href={workspaceHref(workspace.slug, `data/hub/${item.dataset_id}`)} className="hover:underline">
                          {item.dataset_name}
                        </Link>
                      </td>
                      <td className="pr-3">
                        <Badge tone={statusTone(item.state)}>{item.state.replaceAll("_", " ")}</Badge>
                      </td>
                      <td className="pr-3">{item.source_version ?? "Unknown"}</td>
                      <td className="pr-3">{item.data_through ?? "Unknown"}</td>
                      <td className="max-w-md text-[var(--muted)]">{item.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {quality.limitations.map((item) => (
            <p key={item} className="text-sm text-[var(--muted)]">
              {item}
            </p>
          ))}
        </section>
      ) : null}

      {tab === "Contracts" ? (
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
            <tr>
              <th className="py-2">Rule</th>
              <th>Dataset</th>
              <th>Status</th>
              <th>Violations</th>
              <th>Evaluated</th>
              <th>Provenance</th>
            </tr>
          </thead>
          <tbody>
            {quality.rules.map((rule) => (
              <tr key={`${rule.contract_id}-${rule.rule_id}-${rule.column ?? ""}`} className="border-t border-[var(--border)]">
                <td className="py-2">
                  <p className="font-medium">{rule.kind.replaceAll("_", " ")}</p>
                  <p className="text-xs text-[var(--muted)]">{rule.column ?? "—"}</p>
                </td>
                <td>
                  <Link
                    href={workspaceHref(workspace.slug, `data/hub/${rule.dataset_id}`)}
                    className="hover:underline"
                  >
                    {rule.dataset_name}
                  </Link>
                </td>
                <td>
                  <Badge tone={statusTone(rule.status)}>{rule.status.replaceAll("_", " ")}</Badge>
                </td>
                <td>{rule.violation_count ?? "—"}</td>
                <td>{rule.evaluated_record_count ?? "—"}</td>
                <td>
                  <div className="flex flex-col items-start gap-1">
                    <Badge tone={provenanceTone(rule.provenance)}>{provenanceLabel(rule.provenance)}</Badge>
                    {rule.status === "fail" ? (
                      <AttachToInvestigation
                        payload={{
                          kind: "contract_result",
                          dataset_id: rule.dataset_id,
                          contract_id: rule.contract_id,
                          title: rule.contract_name,
                        }}
                      />
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

      {tab === "Quarantine" ? (
        <section className="grid gap-3 md:grid-cols-2">
          {quality.quarantine.map((item) => (
            <article key={item.title} className="rounded-lg border border-[var(--border)] p-4">
              <div className="flex flex-wrap gap-2">
                <Badge tone={provenanceTone(item.provenance)}>{provenanceLabel(item.provenance)}</Badge>
                <Badge tone={item.accessible ? "accent" : "muted"}>
                  {item.accessible ? "Accessible" : "Records unavailable"}
                </Badge>
              </div>
              <h2 className="mt-2 text-lg font-semibold">{item.title}</h2>
              <p className="mt-1 font-mono text-sm">
                {item.record_count == null ? "Count not copied here" : `${item.record_count.toLocaleString("en-GB")} records`}
              </p>
              <p className="mt-2 text-sm text-[var(--muted)]">{item.notes}</p>
              {item.source_reference ? (
                <p className="mt-2 font-mono text-xs text-[var(--muted)]">{item.source_reference}</p>
              ) : null}
              {item.hub_href ? (
                <Link href={item.hub_href} className="mt-3 inline-block text-sm text-[var(--accent)] hover:underline">
                  Open in Data Hub
                </Link>
              ) : null}
            </article>
          ))}
        </section>
      ) : null}

      {tab === "Freshness" ? (
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
            <tr>
              <th className="py-2">Dataset</th>
              <th>State</th>
              <th>Basis</th>
              <th>Observed</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {freshness.map((item) => (
              <tr key={item.dataset_id} className="border-t border-[var(--border)]">
                <td className="py-2">{item.dataset_name}</td>
                <td>
                  <Badge tone={statusTone(item.state)}>{item.state.replaceAll("_", " ")}</Badge>
                </td>
                <td>{item.basis?.replaceAll("_", " ") ?? "—"}</td>
                <td>{item.observed_at ?? "Unknown"}</td>
                <td className="max-w-md text-[var(--muted)]">{item.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

      {tab === "Alerts" ? (
        <section className="space-y-3">
          <p className="text-sm text-[var(--muted)]">
            Conditions are evaluated when this page is requested. Acknowledgement does not resolve the underlying
            evidence. Notifications are not sent.
          </p>
          {alerts.map((alert) => (
            <article key={alert.id} className="rounded-lg border border-[var(--border)] p-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={statusTone(alert.severity)}>{alert.severity}</Badge>
                <Badge tone={provenanceTone(alert.provenance)}>{provenanceLabel(alert.provenance)}</Badge>
                {alert.acknowledged ? <Badge tone="muted">Acknowledged</Badge> : null}
              </div>
              <h2 className="mt-2 font-semibold">{alert.title}</h2>
              <p className="text-sm text-[var(--muted)]">{alert.recommended_action}</p>
              {alert.evaluated_at ? (
                <p className="mt-1 text-xs text-[var(--muted)]">Evaluated {alert.evaluated_at}</p>
              ) : (
                <p className="mt-1 text-xs text-[var(--muted)]">No invented timestamp for this observation.</p>
              )}
              <div className="mt-2 flex flex-wrap gap-2">
                {canEdit && !alert.acknowledged ? (
                  <Button
                    onClick={() =>
                      void acknowledgeAlert(workspace.id, alert.id)
                        .then((updated) =>
                          setAlerts((current) => current.map((item) => (item.id === updated.id ? updated : item))),
                        )
                        .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Acknowledge failed."))
                    }
                  >
                    Acknowledge
                  </Button>
                ) : null}
                <AttachToInvestigation payload={{ kind: "operational_alert", alert_id: alert.id, title: alert.title }} />
              </div>
            </article>
          ))}
        </section>
      ) : null}

      {tab === "Lineage" ? (
        <section className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="space-y-3">
            <p className="text-sm text-[var(--muted)]">
              Explicit application references only. Semantic mappings are not physical processing lineage.
            </p>
            <OpsGraph
              nodes={lineage.nodes.map((node) => ({
                id: node.id,
                label: node.label,
                kind: node.kind,
                status: node.provenance,
              }))}
              edges={lineage.edges.map((edge) => ({
                id: edge.id,
                source: edge.source,
                target: edge.target,
                label: edge.label,
                tone:
                  edge.edge_type === "physical_processing"
                    ? "physical"
                    : edge.edge_type === "semantic_mapping"
                      ? "semantic"
                      : "declared",
              }))}
              selectedId={selectedNode?.id ?? null}
              onSelect={setSelected}
            />
            {lineage.limitations.map((item) => (
              <p key={item} className="text-xs text-[var(--muted)]">
                {item}
              </p>
            ))}
          </div>
          <aside className="space-y-3 text-sm">
            <h2 className="font-semibold">Selected asset</h2>
            {selectedNode ? (
              <>
                <p className="font-medium">{selectedNode.label}</p>
                <Badge tone={provenanceTone(selectedNode.provenance)}>{provenanceLabel(selectedNode.provenance)}</Badge>
                <p className="text-[var(--muted)]">{selectedNode.kind.replaceAll("_", " ")}</p>
                {selectedNode.href ? (
                  <Link href={selectedNode.href} className="text-[var(--accent)] hover:underline">
                    Open resource
                  </Link>
                ) : null}
                <AttachToInvestigation
                  payload={{ kind: "lineage_dependency", asset_id: selectedNode.id, title: selectedNode.label }}
                />
                <p className="text-xs uppercase tracking-wide text-[var(--muted)]">Downstream</p>
                <ul>
                  {(selected ? lineage.downstream : []).length === 0 ? (
                    <li className="text-[var(--muted)]">Select a node to inspect impact.</li>
                  ) : (
                    (selected ? walkLabels(lineage, selected, "down") : []).map((label) => <li key={label}>{label}</li>)
                  )}
                </ul>
              </>
            ) : (
              <p className="text-[var(--muted)]">Select a node to inspect upstream and downstream references.</p>
            )}
          </aside>
        </section>
      ) : null}

      {tab === "Providers" ? (
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
            <tr>
              <th className="py-2">Provider</th>
              <th>Implementation</th>
              <th>Configuration</th>
              <th>Connectivity</th>
              <th>Provenance</th>
            </tr>
          </thead>
          <tbody>
            {providers.map((item) => (
              <tr key={item.id} className="border-t border-[var(--border)]">
                <td className="py-2">
                  <p className="font-medium">{item.title}</p>
                  <p className="max-w-xl text-xs text-[var(--muted)]">{item.notes}</p>
                </td>
                <td>{item.implementation_status}</td>
                <td>{item.configuration_status.replaceAll("_", " ")}</td>
                <td>
                  <Badge tone={statusTone(item.connectivity)}>{item.connectivity}</Badge>
                </td>
                <td>
                  <Badge tone={provenanceTone(item.provenance)}>{provenanceLabel(item.provenance)}</Badge>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </div>
  );
}

function walkLabels(graph: LineageGraph, selected: string, direction: "up" | "down"): string[] {
  const ids = direction === "down" ? graph.downstream : graph.upstream;
  const filtered = graph.nodes.filter((node) => ids.includes(node.id));
  void selected;
  return filtered.map((item) => item.label);
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-lg border border-[var(--border)] p-3">
      <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-lg font-semibold">{value}</p>
      {hint ? <p className="mt-1 text-[11px] text-[var(--muted)]">{hint}</p> : null}
    </div>
  );
}
