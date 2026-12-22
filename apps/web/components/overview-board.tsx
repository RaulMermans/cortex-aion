"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { fetchOverviewAnalytics, formatIndicator, modeLabel, sourceLine } from "@/lib/intelligence";
import { fetchDashboard } from "@/lib/customization";
import { ApiError } from "@/lib/api";
import { BarChart } from "@/components/intelligence/charts";
import { OnboardingPanel } from "@/components/onboarding-panel";
import { Alert } from "@/components/ui/alert";
import { PageHeader } from "@/components/ui/page-header";
import type { DashboardWidgetResult, OverviewResponse } from "@/lib/types";

export function OverviewBoard() {
  const { state, generation, reload } = useWorkspaceContext();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [widgets, setWidgets] = useState<DashboardWidgetResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const workspace = state.kind === "ready" ? state.workspace : null;

  useEffect(() => {
    if (!workspace) return;
    Promise.all([fetchOverviewAnalytics(workspace.id), fetchDashboard(workspace.id)])
      .then(([analytics, dashboard]) => {
        setOverview(analytics);
        setWidgets(dashboard.widgets);
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Overview analytics unavailable."));
  }, [workspace]);

  if (state.kind === "loading") {
    return <p className="text-sm text-[var(--muted)]">Loading workspace…</p>;
  }
  if (state.kind === "error") {
    return (
      <Alert>
        {state.message} {state.status === 0 ? "Start the API on port 8000." : null}
      </Alert>
    );
  }

  const { workspace: current } = state;
  const enabled = current.modules.filter((module) => module.enabled);
  const intelligenceEnabled = enabled.some((module) => module.id === "intelligence");
  const recommendation = nextSetupAction(current.slug, current.data_provider.kind, current.kind, overview);
  const nextAction = enabled.some((module) => recommendation.href === workspaceHref(current.slug, module.route))
    ? recommendation
    : {
        href: workspaceHref(current.slug, "settings"),
        label: "Review workspace configuration",
        detail: "Enable an appropriate module in Settings to continue.",
      };

  const metrics = widgets?.filter((item) => item.type === "metric") ?? [];
  const charts = widgets?.filter((item) => item.type === "metric_breakdown") ?? [];
  const operations = widgets?.filter((item) => item.type !== "metric" && item.type !== "metric_breakdown") ?? [];

  return (
    <div className="space-y-6" data-workspace-generation={generation}>
      <AgentScreenSync module="overview" />
      <PageHeader
        title={current.name}
        description={current.description ?? undefined}
        actions={
          <p className="max-w-xs text-right text-xs text-[var(--muted)]">
            {current.kind}
            {overview?.ontology_status === "published"
              ? ` · Ontology r${overview.published_revision}`
              : " · No published ontology"}
          </p>
        }
      />

      {error ? <Alert>{error}</Alert> : null}

      <OnboardingPanel workspace={current} onChanged={reload} />

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Dashboard</h2>
          <div className="flex gap-3">
            {intelligenceEnabled ? (
              <Link href={workspaceHref(current.slug, "intelligence")} className="text-sm text-[var(--accent)] hover:underline">
                Open Intelligence
              </Link>
            ) : null}
            <Link href={workspaceHref(current.slug, "settings")} className="text-sm text-[var(--muted)] hover:underline">
              Configure
            </Link>
          </div>
        </div>
        {widgets === null ? (
          <p className="text-sm text-[var(--muted)]">Loading dashboard…</p>
        ) : widgets.length === 0 ? (
          <p className="text-sm text-[var(--muted)]">No dashboard widgets are configured.</p>
        ) : (
          <>
            {metrics.length ? (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {metrics.map((widget) => (
                  <WidgetCard
                    key={widget.id}
                    widget={widget}
                    intelligenceEnabled={intelligenceEnabled}
                    slug={current.slug}
                    compact
                  />
                ))}
              </div>
            ) : null}
            {charts.length ? (
              <div className="grid gap-4 lg:grid-cols-2">
                {charts.map((widget) => (
                  <WidgetCard
                    key={widget.id}
                    widget={widget}
                    intelligenceEnabled={intelligenceEnabled}
                    slug={current.slug}
                  />
                ))}
              </div>
            ) : null}
            {operations.length ? (
              <div>
                <h3 className="mb-2 text-xs font-medium tracking-wide text-[var(--muted)]">Operations</h3>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  {operations.map((widget) => (
                    <WidgetCard
                      key={widget.id}
                      widget={widget}
                      intelligenceEnabled={intelligenceEnabled}
                      slug={current.slug}
                      compact
                    />
                  ))}
                </div>
              </div>
            ) : null}
          </>
        )}
      </section>

      <section>
        <h2 className="mb-1 text-sm font-semibold">Next recommended action</h2>
        <p className="text-sm text-[var(--muted)]">{nextAction.detail}</p>
        <Link href={nextAction.href} className="mt-2 inline-block text-sm text-[var(--accent)] hover:underline">
          {nextAction.label}
        </Link>
      </section>
    </div>
  );
}

function WidgetCard({
  widget,
  intelligenceEnabled,
  slug,
  compact = false,
}: {
  widget: DashboardWidgetResult;
  intelligenceEnabled: boolean;
  slug: string;
  compact?: boolean;
}) {
  const payload = widget.payload;
  return (
    <article
      className={
        compact
          ? "rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface)] p-3"
          : "rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface)] p-4"
      }
    >
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-medium">{widget.title}</h3>
        <span className="text-[11px] tracking-wide text-[var(--muted)]">
          {widget.status === "ok" ? (widget.provenance ? modeLabel(widget.provenance) : "Current") : modeLabel(widget.provenance === "blocked" ? "blocked" : widget.status)}
        </span>
      </div>
      {widget.status !== "ok" ? (
        <p className="mt-2 text-sm text-[var(--muted)]">{widget.message ?? "Unavailable"}</p>
      ) : null}
      {widget.status === "ok" && widget.type === "metric" && payload.status ? (
        <div className="mt-2">
          <p className="text-2xl font-semibold tabular-nums">{formatIndicator(payload as never)}</p>
          {sourceLine(payload as never) ? (
            <p className="mt-1 text-[11px] break-words text-[var(--muted)]">{sourceLine(payload as never)}</p>
          ) : null}
        </div>
      ) : null}
      {widget.status === "ok" && widget.type === "metric_breakdown" && Array.isArray(payload.series) ? (
        <div className="mt-3">
          <BarChart points={payload.series as never} />
        </div>
      ) : null}
      {widget.status === "ok" && widget.type === "quality_summary" ? (
        <dl className="mt-2 grid grid-cols-2 gap-2 text-sm">
          <div>Datasets {String(payload.datasets_total ?? "—")}</div>
          <div>Failed rules {String(payload.rules_failed ?? "—")}</div>
        </dl>
      ) : null}
      {widget.status === "ok" && widget.type === "connection_summary" ? (
        <p className="mt-2 text-sm">
          {String(payload.total ?? 0)} registered
          {Object.entries((payload.by_status as Record<string, number>) ?? {}).map(([status, count]) => ` · ${count} ${status.replaceAll("_", " ")}`)}
        </p>
      ) : null}
      {widget.status === "ok" && widget.type === "recent_investigations" ? (
        <p className="mt-2 text-sm">{String(payload.open_count ?? 0)} open investigations</p>
      ) : null}
      {widget.status === "ok" && widget.type === "pending_approvals" ? (
        <p className="mt-2 text-sm">{String(payload.total ?? 0)} pending</p>
      ) : null}
      {intelligenceEnabled && (widget.type === "metric" || widget.type === "metric_breakdown") ? (
        <Link href={workspaceHref(slug, "intelligence")} className="mt-3 inline-block text-sm text-[var(--accent)] hover:underline">
          Analyse
        </Link>
      ) : null}
    </article>
  );
}

function nextSetupAction(slug: string, dataKind: string, kind: string, overview: OverviewResponse | null) {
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
      detail: "Published metrics are calculated from their mapped sources. Open Intelligence to group, filter and inspect evidence.",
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
    detail: "Register local files or external Azure references. Local dataset management does not require an Azure connection.",
  };
}
