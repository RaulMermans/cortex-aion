"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { StateChip } from "@/components/status-chip";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { fetchOverviewAnalytics, formatIndicator, statusTone } from "@/lib/intelligence";
import { ApiError } from "@/lib/api";
import { BarChart } from "@/components/intelligence/charts";
import type { OverviewResponse } from "@/lib/types";

export function OverviewBoard() {
  const { state, generation } = useWorkspaceContext();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  const workspace = state.kind === "ready" ? state.workspace : null;

  useEffect(() => {
    if (!workspace) return;
    fetchOverviewAnalytics(workspace.id)
      .then(setOverview)
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Overview analytics unavailable."));
  }, [workspace]);

  if (state.kind === "loading") {
    return <p className="text-sm text-[var(--muted)]">Loading workspace…</p>;
  }
  if (state.kind === "error") {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {state.message} {state.status === 0 ? "Start the API on port 8000." : null}
      </p>
    );
  }

  const { workspace: current } = state;
  const enabled = current.modules.filter((module) => module.enabled);
  const intelligenceEnabled = enabled.some((module) => module.id === "intelligence");
  const recommendation = nextSetupAction(current.slug, current.data_provider.kind, current.kind, overview);
  const nextAction = enabled.some((module) => recommendation.href === workspaceHref(current.slug, module.route))
    ? recommendation
    : {
        href: workspaceHref(current.slug, "settings/workspaces"),
        label: "Review workspace configuration",
        detail: "Enable an appropriate module in workspace management to continue.",
      };

  return (
    <div className="space-y-6" data-workspace-generation={generation}>
      <AgentScreenSync module="overview" />
      <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">{current.industry}</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">{current.name}</h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-[var(--muted)]">{current.description}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge tone={current.kind === "synthetic" ? "warn" : "accent"}>{current.kind}</Badge>
            <Badge tone="neutral">{current.status}</Badge>
            {overview ? (
              <Badge tone={overview.ontology_status === "published" ? "accent" : "muted"}>
                {overview.ontology_status === "published"
                  ? `Ontology r${overview.published_revision}`
                  : "No published ontology"}
              </Badge>
            ) : null}
          </div>
        </div>
      </section>

      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}

      <section>
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Key indicators</h2>
          {intelligenceEnabled ? (
            <Link href={workspaceHref(current.slug, "intelligence")} className="text-sm text-[var(--accent)] hover:underline">
              Open Intelligence
            </Link>
          ) : null}
        </div>
        {overview?.kpis.length ? (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {overview.kpis.map((item) => (
              <article key={item.metric_id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-medium">{item.metric_name}</p>
                  <Badge tone={statusTone(item.status)}>{item.status.replaceAll("_", " ")}</Badge>
                </div>
                <p className="mt-2 text-2xl font-semibold tabular-nums">{formatIndicator(item)}</p>
                <p className="mt-2 text-xs text-[var(--muted)]">
                  {item.aggregation} · {item.matching_row_count} qualifying rows
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button onClick={() => setOpenId(openId === item.metric_id ? null : item.metric_id)}>Provenance</Button>
                  {intelligenceEnabled ? (
                    <Link
                      href={workspaceHref(current.slug, "intelligence")}
                      className="inline-flex items-center text-sm text-[var(--accent)] hover:underline"
                    >
                      Analyse
                    </Link>
                  ) : null}
                </div>
                {openId === item.metric_id ? (
                  <dl className="mt-3 grid gap-1 text-[11px] text-[var(--muted)]">
                    <div>Revision {item.provenance.ontology_revision_id ?? "—"}</div>
                    <div>Dataset version {item.provenance.dataset_version_id ?? "—"}</div>
                    <div>Provider {item.provenance.provider}</div>
                    <div>Hash {item.provenance.content_hash ?? "—"}</div>
                  </dl>
                ) : null}
              </article>
            ))}
          </div>
        ) : (
          <p className="rounded-lg border border-dashed border-[var(--border)] bg-[var(--surface)] p-4 text-sm text-[var(--muted)]">
            No calculated indicators yet. Publish executable metrics and connect a dataset. This overview does not invent
            business results.
          </p>
        )}
      </section>

      {overview?.featured?.series.length ? (
        <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <h2 className="text-sm font-semibold">{overview.featured.metric_name}</h2>
          <p className="mt-1 text-xs text-[var(--muted)]">Grouped from the published ontology. Missing groups are omitted, not shown as zero.</p>
          <div className="mt-4">
            <BarChart points={overview.featured.series} />
          </div>
        </section>
      ) : null}

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Data connection", current.data_provider.label, current.data_provider.notes],
          ["Agent connection", current.agent_provider.label, current.agent_provider.notes],
          ["Enabled modules", String(enabled.length), "Configuration controls availability, not implementation."],
          ["Configuration", `v${current.configuration_version}`, "Versioned workspace settings in application state."],
        ].map(([label, value, notes]) => (
          <div key={label} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
            <p className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">{label}</p>
            <p className="mt-1 font-medium">{value}</p>
            <p className="mt-2 text-xs text-[var(--muted)]">{notes}</p>
          </div>
        ))}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold">Workspace readiness</h2>
        <ul className="space-y-2">
          {(overview?.readiness ?? []).map((item) => (
            <li key={item} className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm">
              {item}
            </li>
          ))}
          {current.modules
            .filter((module) => module.enabled)
            .map((module) => (
              <li
                key={module.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
              >
                <span>{module.display_name}</span>
                <StateChip state={module.availability} />
              </li>
            ))}
        </ul>
      </section>

      <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
        <h2 className="text-sm font-semibold">Next recommended action</h2>
        <p className="mt-2 text-sm text-[var(--muted)]">{nextAction.detail}</p>
        <Link href={nextAction.href} className="mt-3 inline-block text-sm text-[var(--accent)] hover:underline">
          {nextAction.label}
        </Link>
      </section>
    </div>
  );
}

function nextSetupAction(
  slug: string,
  dataKind: string,
  kind: string,
  overview: OverviewResponse | null,
) {
  if (overview?.next_action && dataKind === "historical_evidence") {
    return {
      href: workspaceHref(slug, "intelligence"),
      label: "Review Intelligence readiness",
      detail:
        "RetailSur metrics stay unpublished as live results until an authorized Azure provider is connected. No historical notebook totals are shown here. No financial metrics are shown here.",
    };
  }
  if (dataKind === "historical_evidence") {
    return {
      href: workspaceHref(slug, "data/hub"),
      label: "Open Data Hub",
      detail:
        "RetailSur’s historical lakehouse is documented in Azure Databricks. Source descriptors are registered in the Data Hub without live connectivity. No financial metrics are shown here.",
    };
  }
  if (overview?.kpis.some((item) => item.status === "ok")) {
    return {
      href: workspaceHref(slug, "intelligence"),
      label: "Explore Intelligence",
      detail: "Published metrics are executing against pinned local datasets. Open Intelligence to group, filter and inspect evidence.",
    };
  }
  if (kind === "synthetic") {
    return {
      href: workspaceHref(slug, "intelligence"),
      label: "Open Intelligence",
      detail:
        "Horizon Hospitality is a synthetic demonstration workspace. Indicators are calculated from the published ontology and local fixtures.",
    };
  }
  return {
    href: workspaceHref(slug, "data/hub"),
    label: "Open Data Hub",
    detail:
      "Register local files or external Azure references. Local dataset management does not require an Azure connection.",
  };
}
