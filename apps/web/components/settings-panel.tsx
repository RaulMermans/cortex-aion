"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ApiError, fetchJson } from "@/lib/api";
import type {
  DashboardWidget, HealthResponse, PublishedMetric, SavedBusinessView, SystemStatus, WorkspaceTemplate } from "@/lib/types";
import { AgentScreenSync } from "@/lib/agent-screen";
import { fetchAgentStatus } from "@/lib/agent";
import { useWorkspaceContext } from "@/lib/workspace-context";
import type { AgentStatusResponse } from "@/lib/types";
import { workspaceHref } from "@/lib/modules";
import {
  applyWorkspaceTemplate,
  fetchSavedViews,
  fetchTemplates,
  patchUserPreferences,
  patchWorkspaceConfiguration,
} from "@/lib/customization";
import { fetchIntelligenceMetrics } from "@/lib/intelligence";
import { Button } from "@/components/ui/button";

const SECTIONS = [
  ["general", "General"],
  ["modules", "Modules"],
  ["template", "Template"],
  ["dashboard", "Dashboard"],
  ["integrations", "Integrations"],
  ["governance", "Governance"],
  ["system", "System"],
] as const;

export function SettingsPanel() {
  const { state: workspaceState, reload } = useWorkspaceContext();
  const workspace = workspaceState.kind === "ready" ? workspaceState.workspace : null;
  const [section, setSection] = useState<(typeof SECTIONS)[number][0]>("general");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [agent, setAgent] = useState<AgentStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [templates, setTemplates] = useState<WorkspaceTemplate[]>([]);
  const [views, setViews] = useState<SavedBusinessView[]>([]);
  const [metrics, setMetrics] = useState<PublishedMetric[]>([]);
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";

  useEffect(() => {
    Promise.all([fetchJson<HealthResponse>("/api/v1/health"), fetchJson<SystemStatus>("/api/v1/system/status")])
      .then(([nextHealth, nextStatus]) => {
        setHealth(nextHealth);
        setStatus(nextStatus);
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Backend unavailable."));
    fetchTemplates().then((body) => setTemplates(body.templates)).catch(() => setTemplates([]));
  }, []);

  useEffect(() => {
    if (!workspace) return;
    fetchAgentStatus(workspace.id).then(setAgent).catch(() => setAgent(null));
    fetchSavedViews(workspace.id).then((body) => setViews(body.views)).catch(() => setViews([]));
    fetchIntelligenceMetrics(workspace.id).then((body) => setMetrics(body.metrics)).catch(() => setMetrics([]));
  }, [workspace]);

  const orderedModules = useMemo(() => workspace?.modules ?? [], [workspace]);

  if (!workspace) return <p className="text-sm text-[var(--muted)]">Loading settings…</p>;

  async function save(body: Record<string, unknown>) {
    if (!workspace) return;
    setError(null);
    try {
      await patchWorkspaceConfiguration(workspace.id, body);
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Could not save configuration.");
    }
  }

  async function saveDashboard(widgets: DashboardWidget[]) {
    // A personal view would hide the list being edited, so the editor returns to the shared one.
    if (workspace?.user_preferences.source === "user") {
      await patchUserPreferences(workspace.id, { restore_dashboard: true }).catch(() => undefined);
    }
    await save({ dashboard: { widgets } });
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[180px_minmax(0,1fr)]">
      <AgentScreenSync module="settings" />
      <nav aria-label="Settings sections" className="space-y-1">
        <h1 className="mb-3 text-lg font-semibold tracking-tight">Settings</h1>
        {SECTIONS.map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setSection(id)}
            className={`block w-full rounded-md px-2 py-1.5 text-left text-sm ${
              section === id ? "bg-[var(--surface-2)] font-medium" : "text-[var(--muted)] hover:bg-[var(--surface-2)]"
            }`}
          >
            {label}
          </button>
        ))}
      </nav>
      <div className="min-w-0 space-y-4">
        {error ? (
          <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
            {error}
          </p>
        ) : null}
        {section === "general" ? (
          <section className="space-y-3">
            <h2 className="text-sm font-semibold">General</h2>
            <p className="text-sm text-[var(--muted)]">
              Workspace defaults apply to everyone. Display density can be stored as a personal preference.
            </p>
            <label className="block text-sm">
              Default landing
              <select
                className="mt-1 block rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5"
                value={workspace.configuration.preferences.default_landing}
                disabled={!canEdit}
                onChange={(event) =>
                  void save({
                    preferences: {
                      ...workspace.configuration.preferences,
                      default_landing: event.target.value,
                    },
                  })
                }
              >
                {workspace.modules
                  .filter((item) => item.enabled)
                  .map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.display_name}
                    </option>
                  ))}
              </select>
            </label>
            <label className="block text-sm">
              Display density
              <select
                className="mt-1 block rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5"
                value={workspace.user_preferences.density}
                onChange={(event) =>
                  void patchUserPreferences(workspace.id, { density: event.target.value }).then(() => reload())
                }
              >
                <option value="comfortable">Comfortable</option>
                <option value="compact">Compact</option>
              </select>
            </label>
            <div className="grid gap-2 sm:grid-cols-2">
              {(["customer", "transaction", "location", "offering"] as const).map((key) => (
                <label key={key} className="block text-sm">
                  {key}
                  <input
                    className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5"
                    defaultValue={workspace.terminology[key]}
                    disabled={!canEdit}
                    onBlur={(event) =>
                      void save({
                        terminology: { ...workspace.configuration.terminology, [key]: event.target.value },
                      })
                    }
                  />
                </label>
              ))}
            </div>
            <p className="text-xs text-[var(--muted)]">
              Resolved labels: {workspace.terminology.customer}, {workspace.terminology.transaction},{" "}
              {workspace.terminology.location}, {workspace.terminology.offering}. Canonical identifiers stay unchanged.
            </p>
            <Link href={workspaceHref(workspace.slug, "settings/workspaces")} className="text-sm text-[var(--accent)] hover:underline">
              Manage workspaces
            </Link>
          </section>
        ) : null}
        {section === "modules" ? (
          <section>
            <h2 className="text-sm font-semibold">Modules and navigation</h2>
            <p className="mt-1 text-sm text-[var(--muted)]">
              Visibility is not authorization. Mandatory modules stay available.
            </p>
            <ul className="mt-3 divide-y divide-[var(--border)] rounded-md border border-[var(--border)]">
              {orderedModules.map((module, index) => (
                <li key={module.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                  <span>
                    {module.display_name}
                    {module.mandatory ? <span className="ml-2 text-xs text-[var(--muted)]">mandatory</span> : null}
                  </span>
                  <span className="flex items-center gap-2">
                    <button
                      type="button"
                      className="text-xs text-[var(--muted)]"
                      disabled={!canEdit || index === 0}
                      onClick={() => {
                        const order = orderedModules.map((item) => item.id);
                        [order[index - 1], order[index]] = [order[index], order[index - 1]];
                        void save({ module_order: order });
                      }}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      className="text-xs text-[var(--muted)]"
                      disabled={!canEdit || index === orderedModules.length - 1}
                      onClick={() => {
                        const order = orderedModules.map((item) => item.id);
                        [order[index + 1], order[index]] = [order[index], order[index + 1]];
                        void save({ module_order: order });
                      }}
                    >
                      Down
                    </button>
                    <input
                      type="checkbox"
                      aria-label={`Enable ${module.display_name}`}
                      checked={module.enabled}
                      disabled={!canEdit || !module.configurable || module.mandatory}
                      onChange={(event) => {
                        const enabled = orderedModules
                          .map((item) =>
                            item.id === module.id ? { ...item, enabled: event.target.checked } : item,
                          )
                          .filter((item) => item.enabled)
                          .map((item) => item.id);
                        void save({ enabled_modules: enabled });
                      }}
                    />
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
        {section === "template" ? (
          <section className="space-y-3">
            <h2 className="text-sm font-semibold">Workspace template</h2>
            <p className="text-sm text-[var(--muted)]">
              Templates fill empty configuration only. They never publish ontology, create datasets or provision cloud
              resources.
            </p>
            <p className="text-sm">
              Current template: {workspace.configuration.template_id ?? "none"} · v
              {workspace.configuration.template_version ?? "—"}
            </p>
            <ul className="space-y-2">
              {templates
                .filter((item) => item.id !== "general")
                .map((item) => (
                  <li key={item.id} className="rounded-md border border-[var(--border)] p-3">
                    <p className="font-medium">{item.name}</p>
                    <p className="text-sm text-[var(--muted)]">{item.description}</p>
                    {canEdit ? (
                      <Button
                        className="mt-2"
                        onClick={() => {
                          if (!window.confirm(`Apply ${item.name}? Existing business configuration will not be overwritten.`)) {
                            return;
                          }
                          void applyWorkspaceTemplate(workspace.id, item.id).then(() => reload());
                        }}
                      >
                        Apply template
                      </Button>
                    ) : null}
                  </li>
                ))}
            </ul>
          </section>
        ) : null}
        {section === "dashboard" ? (
          <section className="space-y-3">
            <h2 className="text-sm font-semibold">Dashboard preferences</h2>
            <p className="max-w-prose text-sm text-[var(--muted)]">
              Until this list is changed, Overview arranges itself from the published metrics. A changed list replaces
              that arrangement for everyone. Each person can still choose a view on Overview.
            </p>
            <ul className="divide-y divide-[var(--border)] rounded-md border border-[var(--border)]">
              {workspace.configuration.dashboard.widgets.map((widget, index) => (
                <li key={widget.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                  <span>
                    {widget.title ||
                      metrics.find((metric) => metric.id === widget.metric_id)?.name ||
                      {
                        metric: "Published metric",
                        metric_breakdown: "Metric breakdown",
                        metric_trend: "Trend",
                        metric_distribution: "Distribution",
                        pipeline_summary: "Pipelines",
                        saved_views: "Saved views",
                        quality_summary: "Data quality",
                        connection_summary: "Connections",
                        recent_investigations: "Investigations",
                        pending_approvals: "Pending approvals",
                      }[widget.type] ||
                      widget.type.replaceAll("_", " ")}
                  </span>
                  <span className="flex gap-2">
                    {widget.type.startsWith("metric") ? (
                      <select
                        aria-label={`Metric for ${widget.id}`}
                        className="rounded border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-xs"
                        value={widget.metric_id ?? ""}
                        disabled={!canEdit}
                        onChange={(event) => {
                          const widgets = workspace.configuration.dashboard.widgets.map((item) =>
                            item.id === widget.id ? { ...item, metric_id: event.target.value || null } : item,
                          );
                          void saveDashboard(widgets);
                        }}
                      >
                        <option value="">First published metric</option>
                        {metrics.map((metric) => (
                          <option key={metric.id} value={metric.id}>
                            {metric.name}
                          </option>
                        ))}
                      </select>
                    ) : null}
                    <button
                      type="button"
                      className="text-xs"
                      disabled={!canEdit || index === 0}
                      onClick={() => {
                        const widgets = [...workspace.configuration.dashboard.widgets];
                        [widgets[index - 1], widgets[index]] = [widgets[index], widgets[index - 1]];
                        void saveDashboard(widgets);
                      }}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      disabled={!canEdit}
                      className="text-xs"
                      onClick={() => {
                        const widgets = workspace.configuration.dashboard.widgets.filter((item) => item.id !== widget.id);
                        void saveDashboard(widgets);
                      }}
                    >
                      Remove
                    </button>
                  </span>
                </li>
              ))}
            </ul>
            {canEdit ? (
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    ["metric", "Metric"],
                    ["metric_trend", "Trend"],
                    ["metric_breakdown", "Breakdown"],
                    ["metric_distribution", "Distribution"],
                    ["quality_summary", "Quality"],
                    ["pipeline_summary", "Pipelines"],
                    ["connection_summary", "Connections"],
                    ["recent_investigations", "Investigations"],
                    ["pending_approvals", "Approvals"],
                    ["saved_views", "Saved views"],
                  ] as const
                ).map(([type, label]) => (
                  <Button
                    key={type}
                    onClick={() => {
                      const widgets = [
                        ...workspace.configuration.dashboard.widgets,
                        { id: `${type}-${Date.now()}`, type, metric_id: null, title: null },
                      ];
                      void saveDashboard(widgets);
                    }}
                  >
                    Add {label}
                  </Button>
                ))}
                <Button
                  onClick={() =>
                    void patchUserPreferences(workspace.id, { restore_dashboard: true }).then(() => reload())
                  }
                >
                  Restore defaults
                </Button>
              </div>
            ) : null}
            <div>
              <h3 className="text-sm font-semibold">Saved views</h3>
              {views.length === 0 ? <p className="mt-1 text-sm text-[var(--muted)]">No saved views or segments.</p> : null}
              <ul className="mt-2 space-y-1 text-sm">
                {views.map((view) => (
                  <li key={`${view.kind}-${view.id}`}>
                    <Link href={view.href} className="hover:underline">
                      {view.name}
                    </Link>
                    <span className="ml-2 text-xs text-[var(--muted)]">
                      {view.kind.replace("_", " ")}
                      {view.stale ? " · stale revision" : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        ) : null}
        {section === "integrations" ? (
          <section className="space-y-2">
            <h2 className="text-sm font-semibold">Integrations</h2>
            <p className="text-sm text-[var(--muted)]">
              Connection authorization stays operator-controlled. Secrets are never shown here.
            </p>
            <Link href={workspaceHref(workspace.slug, "data/connections")} className="text-sm text-[var(--accent)] hover:underline">
              Open Integration Hub
            </Link>
          </section>
        ) : null}
        {section === "governance" ? (
          <section className="space-y-2">
            <h2 className="text-sm font-semibold">Governance capabilities</h2>
            <p className="text-sm text-[var(--muted)]">
              Approvals and action policy cannot be disabled from workspace customization. Local identity is
              process-configured and is not production IAM.
            </p>
            <Link href={workspaceHref(workspace.slug, "approvals")} className="text-sm text-[var(--accent)] hover:underline">
              Open Approval Center
            </Link>
          </section>
        ) : null}
        {section === "system" ? (
          <section className="space-y-3">
            <h2 className="text-sm font-semibold">Settings / system status</h2>
            <p className="text-sm text-[var(--muted)]">
              Local application configuration. Identity is server-controlled. This is not production multi-tenant security.
            </p>
            {health && status ? (
              <dl className="divide-y divide-[var(--border)] rounded-md border border-[var(--border)]">
                {(
                  [
                    ["API health", health.status],
                    ["Service", health.service],
                    ["Version", status.version],
                    ["Environment", status.environment],
                    ["CORTEX_MODE", status.mode],
                    ["Azure configured", String(status.azure_configured)],
                    ["Data provider", status.data_provider.id],
                    ["Agent provider", status.agent_provider.id],
                    ["Agent reason", status.agent_provider.reason ?? "not_configured"],
                    ["Active workspace", workspace.name],
                    ["Workspace data", workspace.data_provider.kind],
                  ] as const
                ).map(([label, value]) => (
                  <div key={label} className="flex items-center justify-between gap-4 px-3 py-2 text-sm">
                    <dt className="text-[var(--muted)]">{label}</dt>
                    <dd className="font-mono text-xs">{value}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="text-sm text-[var(--muted)]">Checking API…</p>
            )}
            {agent ? (
              <p className="text-sm text-[var(--muted)]">
                Agent runtime: Microsoft Foundry is {agent.foundry_connected ? "connected" : "not configured"}.
              </p>
            ) : (
              <p className="text-sm">Microsoft Foundry is not configured.</p>
            )}
          </section>
        ) : null}
      </div>
    </div>
  );
}
