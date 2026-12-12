"use client";

import { FormEvent, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { createMetric } from "@/lib/ontology";
import { ApiError } from "@/lib/api";
import type { OntologyEntity } from "@/lib/types";

export function MetricEditor({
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
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [entityId, setEntityId] = useState(entities[0]?.id ?? "");
  const [aggregation, setAggregation] = useState("count");
  const [measureId, setMeasureId] = useState("");
  const [currencyId, setCurrencyId] = useState("");
  const [unit, setUnit] = useState("");
  const [filterProperty, setFilterProperty] = useState("");
  const [filterOperator, setFilterOperator] = useState("neq");
  const [filterValue, setFilterValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const entity = useMemo(() => entities.find((item) => item.id === entityId), [entities, entityId]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const filters =
      filterProperty && filterOperator
        ? [{ property_id: filterProperty, operator: filterOperator, value: filterValue || undefined }]
        : [];
    try {
      await createMetric(workspaceId, {
        name,
        description,
        entity_type_id: entityId,
        aggregation,
        measure_property_id: measureId || undefined,
        currency_property_id: currencyId || undefined,
        unit: unit || undefined,
        filters,
        null_treatment: "skip",
      });
      onSaved();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Unable to save metric.");
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-lg font-semibold">Define metric</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Definitions are stored here. Intelligence executes published revisions when data is available.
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
        Business meaning
        <textarea
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          rows={3}
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-sm">
          Entity
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={entityId}
            onChange={(event) => setEntityId(event.target.value)}
          >
            {entities.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Aggregation
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={aggregation}
            onChange={(event) => setAggregation(event.target.value)}
          >
            {["count", "count_distinct", "sum", "average", "min", "max"].map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Measure property
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={measureId}
            onChange={(event) => setMeasureId(event.target.value)}
          >
            <option value="">None (count)</option>
            {entity?.properties.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          Currency property
          <select
            className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
            value={currencyId}
            onChange={(event) => setCurrencyId(event.target.value)}
          >
            <option value="">None</option>
            {entity?.properties.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="block text-sm">
        Unit
        <input
          className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5"
          value={unit}
          onChange={(event) => setUnit(event.target.value)}
          placeholder="EUR"
        />
      </label>
      <fieldset className="space-y-2 rounded-md border border-[var(--border)] p-3">
        <legend className="px-1 text-sm">Optional filter</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          <select
            className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
            value={filterProperty}
            onChange={(event) => setFilterProperty(event.target.value)}
            aria-label="Filter property"
          >
            <option value="">No filter</option>
            {entity?.properties.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
          <select
            className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
            value={filterOperator}
            onChange={(event) => setFilterOperator(event.target.value)}
            aria-label="Filter operator"
          >
            {["eq", "neq", "contains", "gt", "gte", "lt", "lte", "is_null", "is_not_null"].map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
          <input
            className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-sm"
            value={filterValue}
            onChange={(event) => setFilterValue(event.target.value)}
            placeholder="Value"
            aria-label="Filter value"
          />
        </div>
      </fieldset>
      <Button type="submit" variant="primary">
        Save metric definition
      </Button>
    </form>
  );
}
