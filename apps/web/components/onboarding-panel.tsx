"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { fetchOnboarding, patchWorkspaceConfiguration } from "@/lib/customization";
import { workspaceHref } from "@/lib/modules";
import { useWorkspaceContext } from "@/lib/workspace-context";
import type { OnboardingResponse, WorkspaceDetail } from "@/lib/types";
import { Button } from "@/components/ui/button";

export function OnboardingPanel({
  workspace,
  onChanged,
}: {
  workspace: WorkspaceDetail;
  onChanged: () => Promise<void> | void;
}) {
  const { demo } = useWorkspaceContext();
  const [state, setState] = useState<OnboardingResponse | null>(null);

  useEffect(() => {
    fetchOnboarding(workspace.id).then(setState).catch(() => setState(null));
  }, [workspace.id, workspace.updated_at]);

  if (demo || !state || state.dismissed || state.ready) return null;
  const canEdit = workspace.role === "owner" || workspace.role === "editor";

  async function skip(stepId: string) {
    const skipped = Array.from(new Set([...(workspace.configuration.onboarding.skipped_steps ?? []), stepId]));
    await patchWorkspaceConfiguration(workspace.id, {
      onboarding: { skipped_steps: skipped, dismissed: false },
    });
    await onChanged();
    setState(await fetchOnboarding(workspace.id));
  }

  async function dismiss() {
    await patchWorkspaceConfiguration(workspace.id, {
      onboarding: { skipped_steps: workspace.configuration.onboarding.skipped_steps, dismissed: true },
    });
    await onChanged();
  }

  return (
    <section className="rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface)] p-3">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold">Workspace setup</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Progress reflects persisted configuration and verified capability. Completing a form does not mark the
            workspace ready.
          </p>
        </div>
        {canEdit ? (
          <Button variant="ghost" onClick={() => void dismiss()}>
            Dismiss
          </Button>
        ) : null}
      </div>
      <ol className="mt-3 divide-y divide-[var(--border)]">
        {state.steps.map((step) => (
          <li key={step.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
            <div>
              <p className="font-medium">
                {step.title}
                <span className="ml-2 text-xs font-normal text-[var(--muted)]">{step.status}</span>
              </p>
              <p className="text-xs text-[var(--muted)]">{step.detail}</p>
            </div>
            <div className="flex gap-2">
              {step.href ? (
                <Link href={workspaceHref(workspace.slug, step.href)} className="text-sm text-[var(--accent)] hover:underline">
                  Open
                </Link>
              ) : null}
              {canEdit && !step.essential && step.status === "incomplete" ? (
                <button type="button" className="text-sm text-[var(--muted)] hover:underline" onClick={() => void skip(step.id)}>
                  Skip
                </button>
              ) : null}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
