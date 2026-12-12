"use client";

import { FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { fetchCatalog, fetchSchema, fetchVersions } from "@/lib/data-hub";
import { createEntity, patchEntity } from "@/lib/ontology";
import { slugify } from "@/lib/modules";
import { ApiError } from "@/lib/api";
import type { ColumnSchema, DatasetSummary, OntologyEntity, VersionSummary } from "@/lib/types";

const SEMANTIC = [
  "identifier",
  "text",
  "integer",
  "decimal",
  "boolean",
  "date",
  "timestamp",
  "currency_amount",
  "currency_code",
  "category",
  "percentage",
] as const;

type PropertyDraft = {
  name: string;
  slug: string;
  semantic_type: (typeof SEMANTIC)[number];
  required: boolean;
  is_identifier: boolean;
  column_id: string;
};

export function EntityEditor({
  workspaceId,
  entity,
  onClose,
  onSaved,
}: {
  workspaceId: string;
  entity: OntologyEntity | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [name, setName] = useState(entity?.name ?? "");
  const [description, setDescription] = useState(entity?.description ?? "");
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [datasetId, setDatasetId] = useState(entity?.dataset_mapping?.dataset_id ?? "");
  const [versions, setVersions] = useState<VersionSummary[]>([]);
  const [versionId, setVersionId] = useState(entity?.dataset_mapping?.dataset_version_id ?? "");
  const [columns, setColumns] = useState<ColumnSchema[]>([]);
  const [properties, setProperties] = useState<PropertyDraft[]>([]);
  const [identitySlug, setIdentitySlug] = useState("");
  const [confirmed, setConfirmed] = useState(entity?.identity_confirmed ?? false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    fetchCatalog(workspaceId).then((response) => setDatasets(response.datasets));
  }, [workspaceId]);

  useEffect(() => {
    if (!datasetId) return;
    fetchVersions(workspaceId, datasetId).then((response) => {
      setVersions(response.versions);
      if (!versionId) {
        const current = response.versions.find((item) => item.is_current);
        setVersionId(current?.id ?? response.versions[0]?.id ?? "");
      }
    });
  }, [datasetId, versionId, workspaceId]);

  useEffect(() => {
    if (!datasetId || !versionId) return;
    fetchSchema(workspaceId, datasetId, versionId).then((schema) => {
      setColumns(schema.columns);
      if (!entity) {
        const drafts = schema.columns.map((column, index) => ({
          name: column.name.replaceAll("_", " "),
          slug: slugify(column.name),
          semantic_type: (column.potential_identifier ? "identifier" : suggestSemantic(column.inferred_type)) as PropertyDraft["semantic_type"],
          required: index === 0,
          is_identifier: Boolean(column.potential_identifier),
          column_id: column.id,
        }));
        setProperties(drafts);
        const identity = drafts.find((item) => item.is_identifier) ?? drafts[0];
        if (identity) setIdentitySlug(identity.slug);
      }
    });
  }, [datasetId, entity, versionId, workspaceId]);

  useEffect(() => {
    if (!entity) return;
    setProperties(
      entity.properties.map((item) => ({
        name: item.name,
        slug: item.slug,
        semantic_type: item.semantic_type as PropertyDraft["semantic_type"],
        required: item.required,
        is_identifier: item.is_identifier,
        column_id: item.mapping?.column_id ?? "",
      })),
    );
    const identity = entity.properties.find((item) => item.id === entity.identity_property_id);
    setIdentitySlug(identity?.slug ?? "");
  }, [entity]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const payload = {
      name,
      description,
      dataset_id: datasetId || undefined,
      dataset_version_id: versionId || undefined,
      identity_property_slug: identitySlug || undefined,
      identity_confirmed: confirmed,
      properties: properties.map((item, index) => ({
        ...item,
        column_id: item.column_id || undefined,
        display_order: index,
      })),
    };
    try {
      if (entity) await patchEntity(workspaceId, entity.id, payload);
      else await createEntity(workspaceId, payload);
      onSaved();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Unable to save entity.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{entity ? "Edit entity type" : "New entity type"}</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Suggested property names are a convenience. Semantic mappings stay explicit.
          </p>
        </div>
        <Button type="button" onClick={onClose}>
          Close
        </Button>
      </div>
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <label className="block text-sm">
        Name
        <input
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={name}
          onChange={(event) => setName(event.target.value)}
          required
        />
      </label>
      <label className="block text-sm">
        Business purpose
        <textarea
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          rows={3}
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-sm">
          Mapped dataset
          <select
            aria-label="Mapped dataset"
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={datasetId}
            onChange={(event) => {
              setDatasetId(event.target.value);
              setVersionId("");
            }}
          >
            <option value="">Select dataset</option>
            {datasets.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Dataset version
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={versionId}
            onChange={(event) => setVersionId(event.target.value)}
          >
            <option value="">Select version</option>
            {versions.map((item) => (
              <option key={item.id} value={item.id}>
                Version {item.version_number}
                {item.is_current ? " (current)" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
            <tr>
              <th className="pb-2">Property</th>
              <th className="pb-2">Semantic type</th>
              <th className="pb-2">Source column</th>
              <th className="pb-2">Identity</th>
            </tr>
          </thead>
          <tbody>
            {properties.map((item, index) => (
              <tr key={item.slug || String(index)} className="border-t border-[var(--border)]">
                <td className="py-2">
                  <input
                    className="w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1"
                    value={item.name}
                    onChange={(event) =>
                      setProperties((current) =>
                        current.map((row, rowIndex) =>
                          rowIndex === index ? { ...row, name: event.target.value, slug: slugify(event.target.value) } : row,
                        ),
                      )
                    }
                    aria-label={`Property name ${index + 1}`}
                  />
                </td>
                <td>
                  <select
                    className="w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1"
                    value={item.semantic_type}
                    onChange={(event) =>
                      setProperties((current) =>
                        current.map((row, rowIndex) =>
                          rowIndex === index
                            ? { ...row, semantic_type: event.target.value as PropertyDraft["semantic_type"] }
                            : row,
                        ),
                      )
                    }
                    aria-label={`Semantic type ${item.name}`}
                  >
                    {SEMANTIC.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <select
                    className="w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1"
                    value={item.column_id}
                    onChange={(event) =>
                      setProperties((current) =>
                        current.map((row, rowIndex) =>
                          rowIndex === index ? { ...row, column_id: event.target.value } : row,
                        ),
                      )
                    }
                    aria-label={`Source column ${item.name}`}
                  >
                    <option value="">Unmapped</option>
                    {columns.map((column) => (
                      <option key={column.id} value={column.id}>
                        {column.name} ({column.inferred_type})
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <input
                    type="radio"
                    name="identity"
                    checked={identitySlug === item.slug}
                    onChange={() => setIdentitySlug(item.slug)}
                    aria-label={`Use ${item.name} as identity`}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
        <span>
          I confirm this identity property is the business identifier. A potentially unique source column is not
          automatic.
        </span>
      </label>
      <div className="flex gap-2">
        <Button type="submit" variant="primary" disabled={saving}>
          {saving ? "Saving…" : "Save entity"}
        </Button>
        <Button type="button" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function suggestSemantic(inferred: string): PropertyDraft["semantic_type"] {
  if (inferred === "integer") return "integer";
  if (inferred === "decimal") return "decimal";
  if (inferred === "boolean") return "boolean";
  if (inferred === "date") return "date";
  if (inferred === "timestamp") return "timestamp";
  return "text";
}
