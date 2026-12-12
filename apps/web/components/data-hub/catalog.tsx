"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { availabilityLabel, fetchCatalog, formatUnknown } from "@/lib/data-hub";
import { workspaceHref } from "@/lib/modules";
import { ApiError } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { DatasetSummary } from "@/lib/types";

export function DataHubCatalog() {
  const { state } = useWorkspaceContext();
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [stats, setStats] = useState<{
    dataset_count: number;
    available_count: number;
    registered_not_connected_count: number;
    archived_count: number;
    source_count: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [availability, setAvailability] = useState("all");
  const [sourceType, setSourceType] = useState("all");
  const [includeArchived, setIncludeArchived] = useState(false);

  const workspace = state.kind === "ready" ? state.workspace : null;

  useEffect(() => {
    if (!workspace) return;
    let cancelled = false;
    fetchCatalog(workspace.id, includeArchived)
      .then((response) => {
        if (cancelled) return;
        setDatasets(response.datasets);
        setStats(response.statistics);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : "Unable to load the catalog.");
      });
    return () => {
      cancelled = true;
    };
  }, [workspace, includeArchived]);

  const filtered = useMemo(() => {
    return datasets.filter((item) => {
      const haystack = `${item.name} ${item.source_name} ${item.slug} ${item.provenance_kind}`.toLowerCase();
      if (search && !haystack.includes(search.toLowerCase())) return false;
      if (availability !== "all" && item.availability !== availability) return false;
      if (sourceType === "connected" && item.availability !== "available") return false;
      if (sourceType === "external" && item.availability !== "registered_not_connected") return false;
      if (sourceType === "synthetic" && item.provenance_kind !== "synthetic_demo") return false;
      return true;
    });
  }, [availability, datasets, search, sourceType]);

  if (!workspace) return null;
  const canEdit = workspace.role === "owner" || workspace.role === "editor";

  return (
    <div className="space-y-5">
      <AgentScreenSync module="data.hub" />
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Data Hub</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">{workspace.name} datasets</h1>
          <p className="mt-2 max-w-2xl text-sm text-[var(--muted)]">
            Catalog, inspect and onboard tabular datasets for this workspace. Azure remains unconnected unless a
            future provider is verified.
          </p>
        </div>
        <div className="flex gap-2">
          <Link href={workspaceHref(workspace.slug, "data/hub/sources")}>
            <Button>Sources</Button>
          </Link>
          {canEdit ? (
            <Link href={workspaceHref(workspace.slug, "data/hub/new")}>
              <Button variant="primary">Add dataset</Button>
            </Link>
          ) : null}
        </div>
      </header>

      {stats ? (
        <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[
            ["Active datasets", stats.dataset_count],
            ["Locally available", stats.available_count],
            ["Registered, not connected", stats.registered_not_connected_count],
            ["Sources", stats.source_count],
          ].map(([label, value]) => (
            <div key={String(label)} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
              <p className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">{label}</p>
              <p className="mt-1 text-xl font-semibold">{value}</p>
            </div>
          ))}
        </section>
      ) : null}

      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col text-xs text-[var(--muted)]">
          Search
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="mt-1 h-9 w-64 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm text-[var(--text)]"
            placeholder="Name, source, provenance"
          />
        </label>
        <label className="flex flex-col text-xs text-[var(--muted)]">
          Availability
          <select
            value={availability}
            onChange={(event) => setAvailability(event.target.value)}
            className="mt-1 h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
          >
            <option value="all">All</option>
            <option value="available">Available</option>
            <option value="registered_not_connected">Not connected</option>
            <option value="missing_local_file">Missing file</option>
          </select>
        </label>
        <label className="flex flex-col text-xs text-[var(--muted)]">
          Origin
          <select
            value={sourceType}
            onChange={(event) => setSourceType(event.target.value)}
            className="mt-1 h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
          >
            <option value="all">All</option>
            <option value="connected">Local / synthetic files</option>
            <option value="external">External references</option>
            <option value="synthetic">Synthetic demo</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={(event) => setIncludeArchived(event.target.checked)}
          />
          Include archived
        </label>
      </div>

      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}

      <div className="overflow-x-auto rounded-lg border border-[var(--border)] bg-[var(--surface)]">
        <table className="w-full min-w-[860px] text-left text-sm">
          <thead className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
            <tr>
              {["Name", "Source", "Format", "Records", "Columns", "Version", "Availability", "Updated", "Provenance"].map(
                (heading) => (
                  <th key={heading} className="px-3 py-2 font-medium">
                    {heading}
                  </th>
                ),
              )}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={9} className="px-3 py-8 text-center text-[var(--muted)]">
                  No datasets match the current filters.
                </td>
              </tr>
            ) : (
              filtered.map((item) => (
                <tr key={item.id} className="border-t border-[var(--border)] hover:bg-[var(--surface-2)]">
                  <td className="px-3 py-2">
                    <Link
                      href={workspaceHref(workspace.slug, `data/hub/${item.id}`)}
                      className="font-medium text-[var(--accent)] hover:underline"
                    >
                      {item.name}
                    </Link>
                    <div className="text-xs text-[var(--muted)]">{item.slug}</div>
                  </td>
                  <td className="px-3 py-2">{item.source_name}</td>
                  <td className="px-3 py-2 uppercase">{item.format}</td>
                  <td className="px-3 py-2">{formatUnknown(item.row_count)}</td>
                  <td className="px-3 py-2">{formatUnknown(item.column_count)}</td>
                  <td className="px-3 py-2">{formatUnknown(item.current_version_number)}</td>
                  <td className="px-3 py-2">
                    <Badge tone={item.availability === "available" ? "accent" : "warn"}>
                      {availabilityLabel(item.availability)}
                    </Badge>
                  </td>
                  <td className="px-3 py-2 text-[var(--muted)]">{item.updated_at.slice(0, 10)}</td>
                  <td className="px-3 py-2 text-xs">{item.provenance_kind.replaceAll("_", " ")}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
