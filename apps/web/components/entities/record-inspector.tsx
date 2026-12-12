"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import {
  entityHref,
  fetchEntityRecord,
  queryRelatedRecords,
  recordHref,
} from "@/lib/entities";
import { ApiError } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import { RecordTable } from "@/components/entities/record-table";
import { currencyFromRecord, formatProperty, readinessLabel } from "@/lib/format-semantic";
import type { RecordDetail, RelatedQueryResponse, RelationshipSummary } from "@/lib/types";

export function RecordInspector({
  entitySlug,
  recordIdentity,
}: {
  entitySlug: string;
  recordIdentity: string;
}) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [detail, setDetail] = useState<RecordDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openRel, setOpenRel] = useState<string | null>(null);
  const [related, setRelated] = useState<RelatedQueryResponse | null>(null);

  useEffect(() => {
    if (!workspace) return;
    setError(null);
    setRelated(null);
    fetchEntityRecord(workspace.id, entitySlug, recordIdentity)
      .then(setDetail)
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Record unavailable."));
  }, [workspace, entitySlug, recordIdentity]);

  async function loadRelated(item: RelationshipSummary) {
    if (!workspace || !detail?.record.record_identity) return;
    setOpenRel(item.relationship_id);
    const payload = await queryRelatedRecords(workspace.id, entitySlug, detail.record.record_identity, {
      relationship_id: item.relationship_id,
      direction: item.direction,
      page: 1,
      page_size: 10,
    });
    setRelated(payload);
  }

  if (!workspace) return null;
  if (error) {
    return (
      <section className="max-w-xl space-y-3">
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
        <Link href={entityHref(workspace.slug, entitySlug)} className="text-sm text-[var(--accent)] hover:underline">
          Back to {entitySlug}
        </Link>
      </section>
    );
  }
  if (!detail) return <p className="text-sm text-[var(--muted)]">Opening record…</p>;

  const currency = currencyFromRecord(detail.record.properties);
  const identity = detail.record.record_identity ?? recordIdentity;

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_18rem]">
      <AgentScreenSync
        module="customers"
        attachment={{
          resource_type: "entity_record",
          entity_type_id: detail.entity.id,
          record_identity: identity,
          resource_id: identity,
          ontology_revision_id: detail.record.ontology_revision_id,
          label: detail.record.display_label,
        }}
      />
      <div className="space-y-6">
        <header className="space-y-2">
          <p className="text-[11px] uppercase tracking-[0.14em] text-[var(--muted)]">
            <Link href={entityHref(workspace.slug)} className="hover:underline">
              Entities
            </Link>
            {" / "}
            <Link href={entityHref(workspace.slug, detail.entity.slug)} className="hover:underline">
              {detail.entity.plural_name}
            </Link>
          </p>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight">{detail.record.display_label}</h1>
              <p className="mt-1 text-sm text-[var(--muted)]">
                {detail.entity.name} · {identity}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="neutral">{readinessLabel(detail.entity.readiness)}</Badge>
              <AttachToInvestigation
                payload={{
                  kind: "entity_record",
                  entity_type_id: detail.entity.id,
                  record_identity: identity,
                  title: detail.record.display_label ?? identity,
                }}
              />
            </div>
          </div>
        </header>

        <section>
          <h2 className="mb-3 text-sm font-semibold">Properties</h2>
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {detail.record.properties.map((item) => (
              <div key={item.property_id} className="border-b border-[var(--border)] pb-2">
                <dt className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{item.name}</dt>
                <dd className="mt-0.5 text-sm">{formatProperty(item, currency)}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="space-y-3">
          <h2 className="text-sm font-semibold">Related records</h2>
          {detail.relationships.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">No published relationships are declared for this entity.</p>
          ) : (
            detail.relationships.map((item) => (
              <div key={`${item.relationship_id}-${item.direction}`} className="rounded-md border border-[var(--border)]">
                <div className="flex items-center justify-between gap-3 px-3 py-2">
                  <div>
                    <p className="text-sm font-medium">
                      {item.name} → {item.other_entity_name}
                    </p>
                    <p className="text-[11px] text-[var(--muted)]">
                      {item.cardinality.replaceAll("_", " ")}
                      {item.related_count != null ? ` · ${item.related_count}` : item.status === "ok" ? "" : " · count unknown"}
                    </p>
                  </div>
                  <Button
                    onClick={() => void loadRelated(item)}
                    disabled={item.status !== "ok"}
                    aria-label={`Open related ${item.other_entity_name}`}
                  >
                    Open
                  </Button>
                </div>
                {item.warnings.map((warning) => (
                  <p key={warning} className="px-3 pb-2 text-xs text-[var(--warn)]">
                    {warning}
                  </p>
                ))}
                {openRel === item.relationship_id && related ? (
                  <RecordTable
                    workspaceSlug={workspace.slug}
                    entitySlug={item.other_entity_slug}
                    records={related.records}
                    columns={columnsFor(related)}
                  />
                ) : null}
              </div>
            ))
          )}
        </section>

        <section>
          <h2 className="mb-3 text-sm font-semibold">Contextual intelligence</h2>
          {detail.contextual_metrics.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">
              No published metrics can be scoped to this record through a direct property or relationship.
            </p>
          ) : (
            <ul className="grid gap-3 sm:grid-cols-2">
              {detail.contextual_metrics.map((metric) => (
                <li key={metric.metric_id} className="rounded-md border border-[var(--border)] p-3">
                  <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{metric.name}</p>
                  <p className="mt-1 text-lg font-semibold">
                    {metric.status === "ok" ? `${metric.currency ? `${metric.currency} ` : ""}${metric.value}` : metric.status.replaceAll("_", " ")}
                  </p>
                  {metric.message ? <p className="mt-1 text-xs text-[var(--muted)]">{metric.message}</p> : null}
                  <Link
                    href={`${workspaceHref(workspace.slug, "intelligence")}?metric=${metric.metric_id}`}
                    className="mt-2 inline-block text-xs text-[var(--accent)] hover:underline"
                  >
                    Open in Intelligence
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h2 className="mb-3 text-sm font-semibold">Activity</h2>
          {detail.timeline.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">
              No dated source records are configured for a timeline. Dates are not invented.
            </p>
          ) : (
            <ol className="space-y-3">
              {detail.timeline.map((entry, index) => (
                <li key={`${entry.record_identity}-${entry.date_property_id}-${index}`} className="flex gap-3 text-sm">
                  <span className="w-28 shrink-0 text-[var(--muted)]">
                    {entry.date_unknown ? "Unknown date" : entry.occurred_on}
                  </span>
                  <span>
                    <span className="font-medium">{entry.entity_name}</span>
                    {entry.record_identity ? (
                      <>
                        {" · "}
                        <Link
                          href={recordHref(workspace.slug, entry.entity_slug, entry.record_identity)}
                          className="hover:underline"
                        >
                          {entry.display_label}
                        </Link>
                      </>
                    ) : null}
                    <span className="block text-[11px] text-[var(--muted)]">{entry.date_property_name}</span>
                  </span>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>

      <aside className="h-fit space-y-4 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 text-sm">
        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">Source</p>
        <dl className="space-y-2 text-[var(--muted)]">
          <div>
            <dt className="text-[11px] uppercase tracking-wide">Dataset</dt>
            <dd className="text-[var(--text)]">{detail.record.provenance.dataset_name ?? detail.record.dataset_id}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-wide">Version</dt>
            <dd className="text-[var(--text)]">{detail.record.dataset_version_id}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-wide">Revision</dt>
            <dd className="text-[var(--text)]">{detail.record.ontology_revision_id}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-wide">Provider</dt>
            <dd className="text-[var(--text)]">{detail.record.provenance.provider}</dd>
          </div>
        </dl>
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">Aion Agent</p>
          <p className="mt-2 text-xs text-[var(--muted)]">
            Agent context is assembled server-side. Microsoft Foundry is not configured, so no conversation is available.
          </p>
        </div>
        <Link href={workspaceHref(workspace.slug, "data/hub")} className="text-xs text-[var(--accent)] hover:underline">
          Open Data Hub
        </Link>
      </aside>
    </div>
  );
}

function columnsFor(related: RelatedQueryResponse) {
  const first = related.records[0];
  if (!first) return [];
  return first.properties.map((item) => ({
    id: item.property_id,
    slug: item.slug,
    name: item.name,
    semantic_type: item.semantic_type,
    required: false,
    is_identifier: false,
    display_order: 0,
    mapped: item.status !== "unmapped",
    column_name: item.column_name,
    column_id: null,
  }));
}
