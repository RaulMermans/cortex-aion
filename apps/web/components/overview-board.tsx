"use client";

import Link from "next/link";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { StateChip } from "@/components/status-chip";
import { Badge } from "@/components/ui/badge";

export function OverviewBoard() {
  const { state, generation } = useWorkspaceContext();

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

  const { workspace } = state;
  const enabled = workspace.modules.filter((module) => module.enabled);
  const nextAction = nextSetupAction(workspace.slug, workspace.data_provider.kind, workspace.kind);

  return (
    <div className="space-y-6" data-workspace-generation={generation}>
      <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">{workspace.industry}</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">{workspace.name}</h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-[var(--muted)]">{workspace.description}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge tone={workspace.kind === "synthetic" ? "warn" : "accent"}>{workspace.kind}</Badge>
            <Badge tone="neutral">{workspace.status}</Badge>
          </div>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Data connection", workspace.data_provider.label, workspace.data_provider.notes],
          ["Agent connection", workspace.agent_provider.label, workspace.agent_provider.notes],
          ["Enabled modules", String(enabled.length), "Configuration controls availability, not implementation."],
          ["Configuration", `v${workspace.configuration_version}`, "Versioned workspace settings in application state."],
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
          {workspace.modules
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

function nextSetupAction(slug: string, dataKind: string, kind: string) {
  if (dataKind === "historical_evidence") {
    return {
      href: workspaceHref(slug, "data/hub"),
      label: "Review Data Hub (planned)",
      detail:
        "RetailSur’s historical lakehouse is documented in Azure Databricks. Dataset onboarding into this application is Sprint 03. No financial metrics are shown here.",
    };
  }
  if (kind === "synthetic") {
    return {
      href: workspaceHref(slug, "settings"),
      label: "Review workspace settings",
      detail:
        "Horizon Hospitality is a synthetic demonstration workspace. It has no enterprise data. Configure modules here; do not treat this as a live hospitality deployment.",
    };
  }
  return {
    href: workspaceHref(slug, "data/hub"),
    label: "Prepare for dataset onboarding",
    detail:
      "This workspace has no connected enterprise data. Dataset upload and profiling are not implemented in Sprint 02. Configure modules, then continue in Data Hub once Sprint 03 lands.",
  };
}
