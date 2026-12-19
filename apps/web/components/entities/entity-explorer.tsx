"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import {
  createSegment,
  deleteSegment,
  duplicateSegment,
  entityHref,
  fetchEntities,
  fetchSegments,
  parseEntityRoute,
  queryEntityRecords,
} from "@/lib/entities";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { RecordInspector } from "@/components/entities/record-inspector";
import { RecordTable } from "@/components/entities/record-table";
import { readinessLabel } from "@/lib/format-semantic";
import { iconFor } from "@/lib/modules";
import { cn } from "@/lib/utils";
import type { EntityCatalog, EntitySegment, PublishedEntity, RecordQueryResponse } from "@/lib/types";

export function EntityExplorer({ route }: { route: string }) {
  const router = useRouter();
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const parsed = parseEntityRoute(route);
  const [catalog, setCatalog] = useState<EntityCatalog | null>(null);
  const [query, setQuery] = useState<RecordQueryResponse | null>(null);
  const [segments, setSegments] = useState<EntitySegment[]>([]);
  const [search, setSearch] = useState("");
  const [filterProperty, setFilterProperty] = useState("");
  const [filterOperator, setFilterOperator] = useState("eq");
  const [filterValue, setFilterValue] = useState("");
  const [segmentName, setSegmentName] = useState("Saved segment");
  const [visible, setVisible] = useState<string[]>([]);
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const canEdit = workspace?.role === "owner" || workspace?.role === "editor";

  const loadCatalog = useCallback(async () => {
    if (!workspace) return;
    const [entities, saved] = await Promise.all([fetchEntities(workspace.id), fetchSegments(workspace.id)]);
    setCatalog(entities);
    setSegments(saved.segments);
  }, [workspace]);

  useEffect(() => {
    loadCatalog().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Entities unavailable."));
  }, [loadCatalog]);

  const selected = useMemo(() => {
    if (!catalog) return null;
    if (parsed.entitySlug) {
      return catalog.entities.find((item) => item.slug === parsed.entitySlug) ?? null;
    }
    return (
      catalog.entities.find((item) => item.slug === "guest" || item.slug === "customer") ??
      catalog.entities.find((item) => item.readiness === "available") ??
      catalog.entities[0] ??
      null
    );
  }, [catalog, parsed.entitySlug]);

  const loadRecords = useCallback(async () => {
    if (!workspace || !selected) return;
    const filters =
      filterProperty && filterOperator
        ? [{ property_id: filterProperty, operator: filterOperator, value: filterValue || undefined }]
        : [];
    const payload = await queryEntityRecords(workspace.id, selected.slug, {
      ontology_revision_id: selected.ontology_revision_id,
      search: search || undefined,
      filters,
      page,
      page_size: 25,
      visible_property_ids: visible.length ? visible : selected.default_visible_property_ids,
    });
    setQuery(payload);
  }, [workspace, selected, search, filterProperty, filterOperator, filterValue, page, visible]);

  useEffect(() => {
    if (selected && !parsed.recordIdentity) {
      void loadRecords().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Query failed."));
    }
    // Query when the selected entity, page or loader identity changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id, page, parsed.recordIdentity, loadRecords]);

  useEffect(() => {
    setPage(1);
    setVisible(selected?.default_visible_property_ids ?? []);
    setFilterProperty("");
    setFilterValue("");
    setSearch("");
    // Reset query chrome when switching entity types, not when default arrays are reallocated.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id]);

  if (!workspace) return null;
  if (parsed.recordIdentity && parsed.entitySlug) {
    return <RecordInspector entitySlug={parsed.entitySlug} recordIdentity={parsed.recordIdentity} />;
  }

  async function onSearch(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    await loadRecords();
  }

  async function saveSegment() {
    if (!workspace || !selected) return;
    const created = await createSegment(workspace.id, {
      name: segmentName,
      entity_type_id: selected.id,
      ontology_revision_id: selected.ontology_revision_id,
      search: search || null,
      filters:
        filterProperty && filterOperator
          ? [{ property_id: filterProperty, operator: filterOperator, value: filterValue || undefined }]
          : [],
      visible_property_ids: visible,
    });
    setSegments((current) => [created, ...current]);
  }

  function applySegment(segment: EntitySegment) {
    if (!catalog || !workspace) return;
    const entity = catalog.entities.find((item) => item.id === segment.entity_type_id);
    if (entity) router.push(entityHref(workspace.slug, entity.slug));
    setSearch(segment.search ?? "");
    setFilterProperty(segment.filters[0]?.property_id ?? "");
    setFilterOperator(segment.filters[0]?.operator ?? "eq");
    setFilterValue(String(segment.filters[0]?.value ?? ""));
    setVisible(segment.visible_property_ids);
    setPage(1);
  }

  const columns =
    query?.entity.properties.filter((item) => (visible.length ? visible.includes(item.id) : true) && item.mapped) ?? [];

  return (
    <div className="grid gap-6 lg:grid-cols-[13rem_minmax(0,1fr)]">
      <AgentScreenSync
        module="customers"
        attachment={
          selected
            ? {
                resource_type: "entity_type",
                entity_type_id: selected.id,
                resource_id: selected.id,
                ontology_revision_id: selected.ontology_revision_id,
                label: selected.name,
              }
            : null
        }
      />
      <aside className="space-y-5">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Entities</h1>
          <p className="mt-1 text-xs text-[var(--muted)]">
            Published {workspace?.terminology.customer.toLowerCase() ?? "customer"},{" "}
            {workspace?.terminology.transaction.toLowerCase() ?? "transaction"} and related objects.
          </p>
        </div>
        {catalog?.status !== "published" ? (
          <p className="text-sm text-[var(--muted)]">{catalog?.message}</p>
        ) : (
          <ul className="space-y-0.5">
            {catalog.entities.map((item) => {
              const Icon = iconFor(item.icon);
              const active = selected?.id === item.id;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    className={cn(
                      "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm",
                      active ? "bg-[var(--surface-2)] font-medium" : "text-[var(--muted)] hover:bg-[var(--surface-2)]",
                    )}
                    onClick={() => router.push(entityHref(workspace.slug, item.slug))}
                  >
                    <Icon className="size-4 shrink-0" aria-hidden />
                    <span className="flex-1 truncate">{item.plural_name}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        <div>
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">Segments</p>
          <ul className="space-y-1">
            {segments
              .filter((item) => !selected || item.entity_type_id === selected.id)
              .map((item) => (
                <li key={item.id} className="flex items-center gap-1">
                  <button
                    type="button"
                    className="flex-1 truncate rounded-md px-2 py-1 text-left text-sm hover:bg-[var(--surface-2)]"
                    onClick={() => applySegment(item)}
                  >
                    {item.name}
                  </button>
                  {canEdit ? (
                    <>
                      <Button
                        variant="ghost"
                        className="px-1.5"
                        aria-label={`Duplicate ${item.name}`}
                        onClick={() =>
                          duplicateSegment(workspace.id, item.id).then((copy) => setSegments((current) => [copy, ...current]))
                        }
                      >
                        Copy
                      </Button>
                      <Button
                        variant="ghost"
                        className="px-1.5"
                        aria-label={`Delete ${item.name}`}
                        onClick={() =>
                          deleteSegment(workspace.id, item.id).then(() =>
                            setSegments((current) => current.filter((row) => row.id !== item.id)),
                          )
                        }
                      >
                        ×
                      </Button>
                    </>
                  ) : null}
                </li>
              ))}
          </ul>
        </div>
      </aside>

      <section className="min-w-0 space-y-4">
        {error ? (
          <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
            {error}
          </p>
        ) : null}
        {!selected ? (
          <p className="text-sm text-[var(--muted)]">No published entity types are available in this workspace.</p>
        ) : (
          <>
            <header className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-xl font-semibold tracking-tight">{selected.plural_name}</h2>
                <p className="mt-1 max-w-2xl text-sm text-[var(--muted)]">{selected.description}</p>
              </div>
              <Badge tone={selected.readiness === "available" ? "accent" : "warn"}>{readinessLabel(selected.readiness)}</Badge>
            </header>
            {selected.readiness !== "available" ? (
              <UnavailablePanel entity={selected} workspaceSlug={workspace.slug} />
            ) : (
              <>
                <form className="flex flex-wrap items-end gap-2" onSubmit={onSearch}>
                  <label className="flex min-w-[12rem] flex-1 flex-col gap-1 text-xs text-[var(--muted)]">
                    Search
                    <input
                      value={search}
                      onChange={(event) => setSearch(event.target.value)}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm text-[var(--text)]"
                      placeholder="Identity or mapped text"
                    />
                  </label>
                  <label className="flex flex-col gap-1 text-xs text-[var(--muted)]">
                    Filter property
                    <select
                      value={filterProperty}
                      onChange={(event) => setFilterProperty(event.target.value)}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm text-[var(--text)]"
                    >
                      <option value="">None</option>
                      {selected.properties
                        .filter((item) => item.mapped)
                        .map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.name}
                          </option>
                        ))}
                    </select>
                  </label>
                  <label className="flex flex-col gap-1 text-xs text-[var(--muted)]">
                    Operator
                    <select
                      value={filterOperator}
                      onChange={(event) => setFilterOperator(event.target.value)}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm text-[var(--text)]"
                    >
                      <option value="eq">equals</option>
                      <option value="neq">not equals</option>
                      <option value="contains">contains</option>
                    </select>
                  </label>
                  <label className="flex flex-col gap-1 text-xs text-[var(--muted)]">
                    Filter value
                    <input
                      value={filterValue}
                      onChange={(event) => setFilterValue(event.target.value)}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 text-sm text-[var(--text)]"
                    />
                  </label>
                  <Button type="submit" variant="primary">
                    Apply
                  </Button>
                </form>
                <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--muted)]">
                  <span>{query ? `${query.total} matching` : "Loading…"}</span>
                  <details className="relative">
                    <summary className="cursor-pointer list-none rounded-md border border-[var(--border)] px-2 py-1">
                      Columns
                    </summary>
                    <div className="absolute z-10 mt-1 w-56 rounded-md border border-[var(--border)] bg-[var(--surface)] p-2 shadow-lg">
                      {selected.properties
                        .filter((item) => item.mapped)
                        .map((item) => (
                          <label key={item.id} className="flex items-center gap-2 py-0.5 text-sm text-[var(--text)]">
                            <input
                              type="checkbox"
                              checked={visible.includes(item.id)}
                              onChange={(event) => {
                                setVisible((current) =>
                                  event.target.checked ? [...current, item.id] : current.filter((id) => id !== item.id),
                                );
                              }}
                            />
                            {item.name}
                          </label>
                        ))}
                    </div>
                  </details>
                  {canEdit ? (
                    <label className="ml-auto flex items-center gap-2">
                      <input
                        value={segmentName}
                        onChange={(event) => setSegmentName(event.target.value)}
                        aria-label="Segment name"
                        className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-sm text-[var(--text)]"
                      />
                      <Button onClick={() => void saveSegment()}>Save segment</Button>
                    </label>
                  ) : null}
                </div>
                {query?.warnings.map((item) => (
                  <p key={item} className="text-xs text-[var(--warn)]">
                    {item}
                  </p>
                ))}
                <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                  <RecordTable
                    workspaceSlug={workspace.slug}
                    entitySlug={selected.slug}
                    records={query?.records ?? []}
                    columns={columns}
                  />
                </div>
                <div className="flex items-center justify-between text-sm">
                  <Button disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>
                    Previous
                  </Button>
                  <span className="text-[var(--muted)]">Page {page}</span>
                  <Button
                    disabled={!query || page * query.page_size >= query.total}
                    onClick={() => setPage((value) => value + 1)}
                  >
                    Next
                  </Button>
                </div>
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}

function UnavailablePanel({ entity, workspaceSlug }: { entity: PublishedEntity; workspaceSlug: string }) {
  return (
    <div className="max-w-xl space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <p className="text-sm">{entity.readiness_reason}</p>
      <p className="text-sm text-[var(--muted)]">
        An empty table would be misleading. This entity has a published definition, but records are not available in the
        application.
      </p>
      <div className="flex gap-3 text-sm">
        <a href={workspaceHref(workspaceSlug, "data/hub")} className="text-[var(--accent)] hover:underline">
          Data Hub
        </a>
        <a href={workspaceHref(workspaceSlug, "data/ontology")} className="text-[var(--accent)] hover:underline">
          Ontology
        </a>
      </div>
    </div>
  );
}
