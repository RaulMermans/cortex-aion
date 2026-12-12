"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EntityEditor } from "@/components/ontology/entity-editor";
import { OntologyGraphView } from "@/components/ontology/graph-view";
import { MetricEditor } from "@/components/ontology/metric-editor";
import { RelationshipEditor } from "@/components/ontology/relationship-editor";
import { ApiError } from "@/lib/api";
import {
  archiveEntity,
  fetchOntology,
  fetchOntologyGraph,
  fetchRevision,
  fetchRevisions,
  mappingLabel,
  mappingTone,
  migrateMapping,
  publishOntology,
  validateOntology,
} from "@/lib/ontology";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import type {
  OntologyDocument,
  OntologyEntity,
  OntologyGraph,
  OntologyRevision,
  ValidationReport,
} from "@/lib/types";

const TABS = ["Graph", "Entity types", "Relationships", "Metrics", "Validation", "Revisions"] as const;

export function OntologyApp() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [document, setDocument] = useState<OntologyDocument | null>(null);
  const [graph, setGraph] = useState<OntologyGraph | null>(null);
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [revisions, setRevisions] = useState<OntologyRevision[]>([]);
  const [selectedRevision, setSelectedRevision] = useState<OntologyRevision | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Graph");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [editor, setEditor] = useState<"entity" | "relationship" | "metric" | null>(null);
  const [editing, setEditing] = useState<OntologyEntity | null>(null);

  const load = useCallback(async () => {
    if (!workspace) return;
    const [doc, graphDoc, revisionDoc] = await Promise.all([
      fetchOntology(workspace.id),
      fetchOntologyGraph(workspace.id),
      fetchRevisions(workspace.id),
    ]);
    setDocument(doc);
    setGraph(graphDoc);
    setRevisions(revisionDoc.revisions);
    setSelectedId((current) => current ?? doc.entities[0]?.id ?? null);
  }, [workspace]);

  useEffect(() => {
    load().catch((err: unknown) => {
      setError(err instanceof ApiError ? err.message : "Backend unavailable.");
    });
  }, [load]);

  const selected = useMemo(
    () => document?.entities.find((item) => item.id === selectedId) ?? null,
    [document, selectedId],
  );
  const filtered = useMemo(() => {
    const query = search.toLowerCase();
    return (document?.entities ?? []).filter((item) =>
      `${item.name} ${item.slug} ${item.description ?? ""}`.toLowerCase().includes(query),
    );
  }, [document, search]);

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error.startsWith("Backend") || error.includes("failed") ? `Backend unavailable. ${error}` : error}
      </p>
    );
  }
  if (!document || !graph) return <p className="text-sm text-[var(--muted)]">Loading ontology…</p>;
  const canEdit = workspace.role === "owner" || workspace.role === "editor";

  async function runValidate() {
    if (!workspace) return;
    const next = await validateOntology(workspace.id);
    setReport(next);
    setTab("Validation");
    await load();
  }

  async function runPublish() {
    if (!workspace) return;
    await publishOntology(workspace.id, "Published from Ontology workspace");
    await load();
    setTab("Revisions");
  }

  return (
    <div className="space-y-4">
      <AgentScreenSync
        module="data.ontology"
        attachment={
          document.current_revision_id
            ? {
                resource_type: "ontology_revision",
                resource_id: document.current_revision_id,
                ontology_revision_id: document.current_revision_id,
                label: `Published r${document.current_revision}`,
              }
            : null
        }
      />
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Ontology</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">{document.name}</h1>
          <p className="mt-2 max-w-2xl text-sm text-[var(--muted)]">{document.description}</p>
          <p className="mt-2 text-xs text-[var(--muted)]">{document.consumption_note}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge>{document.current_revision ? `Published r${document.current_revision}` : "No published revision"}</Badge>
          {canEdit ? (
            <>
              <Button onClick={() => { setEditing(null); setEditor("entity"); }}>New entity</Button>
              <Button onClick={() => setEditor("relationship")}>New relationship</Button>
              <Button onClick={() => setEditor("metric")}>New metric</Button>
              <Button
                aria-label="Run ontology validation"
                onClick={() => runValidate().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Validate failed."))}
              >
                Validate
              </Button>
              <Button variant="primary" onClick={() => runPublish().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Publish failed."))}>
                Publish revision
              </Button>
            </>
          ) : (
            <Button
              aria-label="Run ontology validation"
              onClick={() => runValidate().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Validate failed."))}
            >
              Validate
            </Button>
          )}
        </div>
      </header>

      <nav className="flex flex-wrap gap-1" aria-label="Ontology sections">
        {TABS.map((item) => (
          <Button key={item} variant={tab === item ? "primary" : "ghost"} onClick={() => setTab(item)}>
            {item}
          </Button>
        ))}
      </nav>

      {editor === "entity" ? (
        <EntityEditor
          workspaceId={workspace.id}
          entity={editing}
          onClose={() => setEditor(null)}
          onSaved={() => {
            setEditor(null);
            load().catch(() => undefined);
          }}
        />
      ) : null}
      {editor === "relationship" ? (
        <RelationshipEditor
          workspaceId={workspace.id}
          entities={document.entities.filter((item) => item.status === "active")}
          onClose={() => setEditor(null)}
          onSaved={() => {
            setEditor(null);
            load().catch(() => undefined);
          }}
        />
      ) : null}
      {editor === "metric" ? (
        <MetricEditor
          workspaceId={workspace.id}
          entities={document.entities.filter((item) => item.status === "active")}
          onClose={() => setEditor(null)}
          onSaved={() => {
            setEditor(null);
            load().catch(() => undefined);
          }}
        />
      ) : null}

      {tab === "Graph" || tab === "Entity types" ? (
        <div className="grid gap-4 xl:grid-cols-[260px_minmax(0,1fr)_320px]">
          <aside className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
            <label className="text-sm">
              Search entities
              <input
                className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Guest, booking…"
              />
            </label>
            <ul className="mt-3 space-y-1">
              {filtered.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    aria-label={item.name}
                    onClick={() => setSelectedId(item.id)}
                    className={`flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-sm ${
                      item.id === selectedId ? "bg-[var(--accent-bg)]" : "hover:bg-[var(--surface-2)]"
                    }`}
                  >
                    <span>{item.name}</span>
                    <Badge tone={mappingTone(item.mapping_status)}>{mappingLabel(item.mapping_status)}</Badge>
                  </button>
                </li>
              ))}
            </ul>
          </aside>
          <section>{tab === "Graph" ? <OntologyGraphView graph={graph} selectedId={selectedId} onSelect={setSelectedId} /> : <EntityTable entities={filtered} onSelect={setSelectedId} />}</section>
          <Inspector
            entity={selected}
            canEdit={canEdit}
            workspaceId={workspace.id}
            onEdit={() => {
              setEditing(selected);
              setEditor("entity");
            }}
            onArchive={async () => {
              if (!selected) return;
              await archiveEntity(workspace.id, selected.id);
              await load();
            }}
            onMigrate={async () => {
              if (!selected?.dataset_mapping?.current_version_id) return;
              await migrateMapping(workspace.id, selected.id, selected.dataset_mapping.current_version_id);
              await load();
            }}
          />
        </div>
      ) : null}

      {tab === "Relationships" ? (
        <section className="overflow-x-auto rounded-lg border border-[var(--border)] bg-[var(--surface)]">
          <table className="w-full text-left text-sm">
            <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2">Relationship</th>
                <th className="px-3 py-2">From</th>
                <th className="px-3 py-2">To</th>
                <th className="px-3 py-2">Cardinality</th>
                <th className="px-3 py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {document.relationships.map((item) => (
                <tr key={item.id} className="border-t border-[var(--border)]">
                  <td className="px-3 py-2">{item.name}</td>
                  <td className="px-3 py-2">{item.source_entity_name}</td>
                  <td className="px-3 py-2">{item.target_entity_name}</td>
                  <td className="px-3 py-2">{item.cardinality.replaceAll("_", " ")}</td>
                  <td className="px-3 py-2">
                    <Badge tone={mappingTone(item.validation_status)}>{mappingLabel(item.validation_status)}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}

      {tab === "Metrics" ? (
        <section className="grid gap-3 md:grid-cols-2">
          {document.metrics.map((item) => (
            <article key={item.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="flex items-start justify-between gap-2">
                <h2 className="font-medium">{item.name}</h2>
                <Badge tone={mappingTone(item.validation_status)}>{mappingLabel(item.validation_status)}</Badge>
              </div>
              <p className="mt-2 text-sm text-[var(--muted)]">{item.description}</p>
              <dl className="mt-3 grid grid-cols-2 gap-2 text-xs text-[var(--muted)]">
                <div>
                  <dt>Entity</dt>
                  <dd className="text-[var(--text)]">{item.entity_name}</dd>
                </div>
                <div>
                  <dt>Aggregation</dt>
                  <dd className="text-[var(--text)]">{item.aggregation}</dd>
                </div>
                <div>
                  <dt>Unit</dt>
                  <dd className="text-[var(--text)]">{item.unit ?? "None"}</dd>
                </div>
                <div>
                  <dt>Execution</dt>
                  <dd className="text-[var(--text)]">{item.executable ? "Definition ready" : "Not executed"}</dd>
                </div>
              </dl>
              <p className="mt-3 text-xs text-[var(--muted)]">{item.execution_note}</p>
            </article>
          ))}
        </section>
      ) : null}

      {tab === "Validation" ? (
        <section className="space-y-3">
          {report ? (
            <>
              <div className="flex flex-wrap gap-2">
                <Badge tone={report.overall_status === "valid" ? "accent" : "warn"}>{report.overall_status}</Badge>
                <Badge>structural {report.structural_status}</Badge>
                <Badge>mapping {report.mapping_status}</Badge>
                <Badge>data {report.data_status}</Badge>
              </div>
              <ul className="space-y-2">
                {report.findings.map((item, index) => (
                  <li key={`${item.message}-${index}`} className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm">
                    <div className="flex flex-wrap gap-2">
                      <Badge tone={item.status === "pass" ? "accent" : item.status === "fail" ? "warn" : "neutral"}>
                        {item.status}
                      </Badge>
                      <Badge>{item.scope}</Badge>
                    </div>
                    <p className="mt-2">{item.message}</p>
                    {Object.keys(item.counts).length ? (
                      <p className="mt-1 text-xs text-[var(--muted)]">
                        {Object.entries(item.counts)
                          .map(([key, value]) => `${key}: ${value}`)
                          .join(" · ")}
                      </p>
                    ) : null}
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="text-sm text-[var(--muted)]">Run validation to inspect structural, mapping and data findings.</p>
          )}
        </section>
      ) : null}

      {tab === "Revisions" ? (
        <section className="grid gap-4 lg:grid-cols-2">
          <ul className="space-y-2">
            {revisions.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-left text-sm"
                  onClick={() =>
                    fetchRevision(workspace.id, item.id)
                      .then(setSelectedRevision)
                      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Revision unavailable."))
                  }
                >
                  <span className="font-medium">Revision {item.revision_number}</span>
                  <span className="ml-2 text-[var(--muted)]">{item.validation_status}</span>
                  <p className="mt-1 text-xs text-[var(--muted)]">{item.notes ?? "No notes"}</p>
                </button>
              </li>
            ))}
          </ul>
          <pre className="max-h-[480px] overflow-auto rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-xs">
            {selectedRevision ? JSON.stringify(selectedRevision.snapshot, null, 2) : "Select a revision to inspect its snapshot."}
          </pre>
        </section>
      ) : null}
    </div>
  );
}

function EntityTable({ entities, onSelect }: { entities: OntologyEntity[]; onSelect: (id: string) => void }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-[var(--border)] bg-[var(--surface)]">
      <table className="w-full text-left text-sm">
        <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
          <tr>
            <th className="px-3 py-2">Entity</th>
            <th className="px-3 py-2">Dataset</th>
            <th className="px-3 py-2">Mapping</th>
          </tr>
        </thead>
        <tbody>
          {entities.map((item) => (
            <tr key={item.id} className="border-t border-[var(--border)]">
              <td className="px-3 py-2">
                <button type="button" className="text-[var(--accent)] hover:underline" onClick={() => onSelect(item.id)}>
                  {item.name}
                </button>
              </td>
              <td className="px-3 py-2">{item.dataset_mapping?.dataset_name ?? "Unmapped"}</td>
              <td className="px-3 py-2">{mappingLabel(item.mapping_status)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Inspector({
  entity,
  canEdit,
  workspaceId,
  onEdit,
  onArchive,
  onMigrate,
}: {
  entity: OntologyEntity | null;
  canEdit: boolean;
  workspaceId: string;
  onEdit: () => void;
  onArchive: () => Promise<void>;
  onMigrate: () => Promise<void>;
}) {
  if (!entity) {
    return (
      <aside className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 text-sm text-[var(--muted)]">
        Select an entity type to inspect mappings and identity.
      </aside>
    );
  }
  return (
    <aside className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <div>
        <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">Entity inspector</p>
        <h2 className="mt-1 text-lg font-semibold">{entity.name}</h2>
        <p className="mt-1 text-sm text-[var(--muted)]">{entity.description}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Badge tone={mappingTone(entity.mapping_status)}>{mappingLabel(entity.mapping_status)}</Badge>
        <Badge>{entity.identity_confirmed ? "Identity confirmed" : "Identity unconfirmed"}</Badge>
      </div>
      {entity.dataset_mapping ? (
        <dl className="space-y-1 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="text-[var(--muted)]">Dataset</dt>
            <dd>{entity.dataset_mapping.dataset_name}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-[var(--muted)]">Pinned version</dt>
            <dd>{entity.dataset_mapping.version_number}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-[var(--muted)]">Availability</dt>
            <dd>{entity.dataset_mapping.availability}</dd>
          </div>
          {entity.dataset_mapping.newer_version_available ? (
            <p className="text-xs text-[var(--warn)]">{entity.dataset_mapping.schema_notes}</p>
          ) : null}
        </dl>
      ) : (
        <p className="text-sm text-[var(--muted)]">No dataset mapping.</p>
      )}
      <div>
        <h3 className="text-sm font-medium">Properties</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {entity.properties.map((item) => (
            <li key={item.id} className="flex justify-between gap-2">
              <span>
                {item.name}
                {item.is_identifier ? " · identity" : ""}
              </span>
              <span className="text-[var(--muted)]">
                {item.semantic_type}
                {item.mapping?.column_name ? ` → ${item.mapping.column_name}` : ""}
              </span>
            </li>
          ))}
        </ul>
      </div>
      {canEdit ? (
        <div className="flex flex-wrap gap-2">
          <Button onClick={onEdit}>Edit</Button>
          {entity.dataset_mapping?.newer_version_available ? (
            <Button onClick={() => onMigrate().catch(() => undefined)}>Migrate to current version</Button>
          ) : null}
          {entity.status === "active" ? (
            <Button onClick={() => onArchive().catch(() => undefined)}>Archive</Button>
          ) : null}
        </div>
      ) : (
        <p className="text-xs text-[var(--muted)]">Viewers can inspect the ontology but cannot publish changes.</p>
      )}
      <p className="text-[10px] text-[var(--muted)]">Workspace {workspaceId.slice(0, 8)}…</p>
    </aside>
  );
}
