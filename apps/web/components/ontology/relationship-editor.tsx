"use client";

import { FormEvent, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { createRelationship } from "@/lib/ontology";
import { ApiError } from "@/lib/api";
import type { OntologyEntity } from "@/lib/types";

export function RelationshipEditor({
  workspaceId,
  entities,
  onClose,
  onSaved,
}: {
  workspaceId: string;
  entities: OntologyEntity[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [sourceId, setSourceId] = useState(entities[0]?.id ?? "");
  const [targetId, setTargetId] = useState(entities[1]?.id ?? entities[0]?.id ?? "");
  const [sourceProperty, setSourceProperty] = useState("");
  const [targetProperty, setTargetProperty] = useState("");
  const [cardinality, setCardinality] = useState("one_to_many");
  const [name, setName] = useState("");
  const [inverse, setInverse] = useState("");
  const [error, setError] = useState<string | null>(null);
  const source = useMemo(() => entities.find((item) => item.id === sourceId), [entities, sourceId]);
  const target = useMemo(() => entities.find((item) => item.id === targetId), [entities, targetId]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await createRelationship(workspaceId, {
        name,
        inverse_name: inverse || undefined,
        cardinality,
        source_entity_type_id: sourceId,
        target_entity_type_id: targetId,
        source_property_id: sourceProperty,
        target_property_id: targetProperty,
      });
      onSaved();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Unable to save relationship.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="flex items-start justify-between">
        <h2 className="text-lg font-semibold">Define relationship</h2>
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
        Relationship name
        <input
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={name}
          onChange={(event) => setName(event.target.value)}
          required
        />
      </label>
      <label className="block text-sm">
        Inverse name
        <input
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={inverse}
          onChange={(event) => setInverse(event.target.value)}
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-sm">
          Source entity
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={sourceId}
            onChange={(event) => setSourceId(event.target.value)}
          >
            {entities.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Target entity
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={targetId}
            onChange={(event) => setTargetId(event.target.value)}
          >
            {entities.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Source property
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={sourceProperty}
            onChange={(event) => setSourceProperty(event.target.value)}
            required
          >
            <option value="">Select</option>
            {source?.properties.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Target property
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={targetProperty}
            onChange={(event) => setTargetProperty(event.target.value)}
            required
          >
            <option value="">Select</option>
            {target?.properties.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="block text-sm">
        Cardinality
        <select
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={cardinality}
          onChange={(event) => setCardinality(event.target.value)}
        >
          <option value="one_to_one">One to one</option>
          <option value="one_to_many">One to many</option>
          <option value="many_to_one">Many to one</option>
        </select>
      </label>
      <p className="text-xs text-[var(--muted)]">Many-to-many links should use an explicit association entity.</p>
      <Button type="submit" variant="primary">
        Save relationship
      </Button>
    </form>
  );
}
