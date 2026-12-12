"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { fetchSources } from "@/lib/data-hub";
import { workspaceHref } from "@/lib/modules";
import { ApiError } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import type { DataSourceSummary } from "@/lib/types";

export function SourcePanel() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [sources, setSources] = useState<DataSourceSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workspace) return;
    fetchSources(workspace.id)
      .then((response) => setSources(response.sources))
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Unable to load sources."));
  }, [workspace]);

  if (!workspace) return null;
  return (
    <div className="space-y-4">
      <div>
        <Link href={workspaceHref(workspace.slug, "data/hub")} className="text-sm text-[var(--accent)] hover:underline">
          Back to catalog
        </Link>
        <h1 className="mt-2 text-2xl font-semibold">Sources</h1>
        <p className="mt-1 text-sm text-[var(--muted)]">Logical origins registered in this workspace.</p>
      </div>
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <ul className="space-y-2">
        {sources.map((source) => (
          <li key={source.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-medium">{source.name}</p>
              <Badge>{source.source_type.replaceAll("_", " ")}</Badge>
            </div>
            <p className="mt-1 text-sm text-[var(--muted)]">{source.description}</p>
            <p className="mt-2 text-xs text-[var(--muted)]">
              {source.provider_kind.replaceAll("_", " ")} · {source.dataset_count} datasets
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}
