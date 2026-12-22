"use client";

import Link from "next/link";
import { EmptyState } from "@/components/empty-state";
import { OverviewBoard } from "@/components/overview-board";
import { SettingsPanel } from "@/components/settings-panel";
import { WorkspaceManager } from "@/components/workspaces/workspace-manager";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { DataHubApp } from "@/components/data-hub/data-hub-app";
import { ConnectionsApp } from "@/components/integrations/connections-app";
import { OntologyApp } from "@/components/ontology/ontology-app";
import { IntelligenceApp } from "@/components/intelligence/intelligence-app";
import { EntityExplorer } from "@/components/entities/entity-explorer";
import { PipelinesApp } from "@/components/operations/pipelines-app";
import { QualityApp } from "@/components/operations/quality-app";
import { InvestigationsApp } from "@/components/investigations/investigations-app";
import { DemoAion } from "@/components/demo/demo-aion";
import { AgentWorkspace } from "@/components/agent/agent-workspace";
import { ApprovalsApp } from "@/components/governance/approvals-app";
import { GovernanceOverviewApp } from "@/components/governance/governance-overview";
import { findModuleByRoute, workspaceHref } from "@/lib/modules";

const SPRINT_HINT: Record<string, string> = {
  commerce: "05",
  agent: "09B",
  automations: "10",
  approvals: "10",
};

export function ModuleScreen({ route }: { route: string }) {
  const { state, demo } = useWorkspaceContext();

  if (state.kind === "loading") {
    return <p className="text-sm text-[var(--muted)]">Resolving workspace…</p>;
  }
  if (state.kind === "error") {
    const unknown = state.status === 404;
    return (
      <section className="max-w-xl space-y-3">
        <h1 className="text-2xl font-semibold">{unknown ? "Workspace not found" : "Workspace unavailable"}</h1>
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {state.message}
        </p>
        <p className="text-sm text-[var(--muted)]">
          {unknown
            ? "The URL does not match an accessible workspace. No other workspace was substituted."
            : "Try again in a minute. When running locally, check that the API is started."}
        </p>
        <Link href="/" className="text-sm text-[var(--accent)] hover:underline">
          Return to Cortex Aion
        </Link>
      </section>
    );
  }

  const { workspace } = state;
  if (workspace.status === "archived" && route !== "settings" && route !== "settings/workspaces") {
    return (
      <section className="max-w-xl space-y-3">
        <h1 className="text-2xl font-semibold">{workspace.name} is archived</h1>
        <p className="text-sm text-[var(--muted)]">
          Archived workspaces cannot be used as the active operating environment. Restore it from workspace
          management.
        </p>
        <Link
          href={workspaceHref(workspace.slug, "settings/workspaces")}
          className="text-sm text-[var(--accent)] hover:underline"
        >
          Open workspace management
        </Link>
      </section>
    );
  }

  if (route === "overview") return <OverviewBoard />;
  if (demo && route.startsWith("settings")) {
    return <NotInDemo title="Settings" slug={workspace.slug} />;
  }
  if (route === "settings/workspaces") return <WorkspaceManager />;
  if (route === "settings") return <SettingsPanel />;

  const hubRoute = route === "data/hub" || route.startsWith("data/hub/");
  const connectionsRoute = route === "data/connections" || route.startsWith("data/connections/");
  const entry = findModuleByRoute(
    workspace.modules,
    hubRoute ? "data/hub" : connectionsRoute ? "data/connections" : route,
  );
  if (!entry) {
    return (
      <section>
        <h1 className="text-2xl font-semibold">Unknown module</h1>
        <p className="mt-2 text-sm text-[var(--muted)]">This path is not part of the platform module registry.</p>
      </section>
    );
  }
  if (demo && !entry.enabled) return <NotInDemo title={entry.display_name} slug={workspace.slug} />;
  if (!entry.enabled) {
    return (
      <section className="max-w-xl space-y-3">
        <h1 className="text-2xl font-semibold">{entry.display_name} is disabled</h1>
        <p className="text-sm text-[var(--muted)]">
          This module is turned off in the {workspace.name} configuration. Direct URLs do not bypass that setting.
        </p>
        <Link
          href={workspaceHref(workspace.slug, "settings/workspaces")}
          className="text-sm text-[var(--accent)] hover:underline"
        >
          Enable it in workspace management
        </Link>
      </section>
    );
  }
  if (entry.id === "data.hub" && entry.availability === "enabled") {
    return <DataHubApp route={route} />;
  }
  if (entry.id === "data.connections" && entry.availability === "enabled") {
    return <ConnectionsApp route={route} />;
  }
  if (entry.id === "data.ontology" && entry.availability === "enabled") {
    return <OntologyApp />;
  }
  if (entry.id === "intelligence" && entry.availability === "enabled") {
    return <IntelligenceApp route={route} />;
  }
  if (entry.id === "customers" && entry.availability === "enabled") {
    return <EntityExplorer route={route} />;
  }
  if (entry.id === "data.pipelines" && entry.availability === "enabled") {
    return <PipelinesApp route={route} />;
  }
  if (entry.id === "data.quality" && entry.availability === "enabled") {
    return <QualityApp route={route} />;
  }
  if (entry.id === "investigations" && entry.availability === "enabled") {
    return <InvestigationsApp route={route} />;
  }
  if (entry.id === "agent" && entry.availability === "enabled") {
    return demo ? <DemoAion page /> : <AgentWorkspace />;
  }
  if (entry.id === "approvals" && entry.availability === "enabled") {
    return <ApprovalsApp />;
  }
  if (entry.id === "automations" && entry.availability === "enabled") {
    return <GovernanceOverviewApp />;
  }
  return (
    <EmptyState
      title={entry.display_name}
      sprint={SPRINT_HINT[entry.id] ?? "later"}
      description={entry.description}
    />
  );
}

function NotInDemo({ title, slug }: { title: string; slug: string }) {
  return (
    <section className="max-w-xl space-y-3">
      <h1 className="text-2xl font-semibold">{title} is not part of this demonstration</h1>
      <p className="text-sm text-[var(--muted)]">Data sources, pipelines and configuration are available only in a private deployment.</p>
      <Link href={workspaceHref(slug, "overview")} className="text-sm text-[var(--accent)] hover:underline">
        Return to the Command Center
      </Link>
    </section>
  );
}
