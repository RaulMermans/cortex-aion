"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import {
  addDatasetVersion,
  availabilityLabel,
  compareVersions,
  fetchContracts,
  fetchDataset,
  fetchProfile,
  fetchSchema,
  fetchVersions,
  formatUnknown,
  previewDataset,
} from "@/lib/data-hub";
import { sendJson } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import { ApiError } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import type {
  ColumnSchema,
  ContractSummary,
  DatasetDetail,
  PreviewResponse,
  ProfileResponse,
  SchemaDiff,
  VersionSummary,
} from "@/lib/types";

const TABS = ["Overview", "Preview", "Schema", "Profile", "Contracts", "Versions"] as const;

export function DatasetDetailView({ datasetId }: { datasetId: string }) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [tab, setTab] = useState<(typeof TABS)[number]>("Overview");
  const [dataset, setDataset] = useState<DatasetDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [versionId, setVersionId] = useState<string | undefined>();

  const load = useCallback(async () => {
    if (!workspace) return;
    const detail = await fetchDataset(workspace.id, datasetId);
    setDataset(detail);
    setVersionId(detail.current_version_id ?? undefined);
  }, [datasetId, workspace]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Dataset unavailable."));
  }, [load]);

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!dataset) return <p className="text-sm text-[var(--muted)]">Loading dataset…</p>;
  const canEdit = workspace.role === "owner" || workspace.role === "editor";
  const connected = dataset.availability === "available";

  return (
    <div className="space-y-4">
      <AgentScreenSync
        module="data.hub"
        attachment={{
          resource_type: "dataset",
          dataset_id: dataset.id,
          resource_id: dataset.id,
          dataset_version_id: dataset.current_version_id,
          label: dataset.name,
        }}
      />
      <Link href={workspaceHref(workspace.slug, "data/hub")} className="text-sm text-[var(--accent)] hover:underline">
        Back to catalog
      </Link>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">{dataset.source_name}</p>
          <h1 className="text-2xl font-semibold">{dataset.name}</h1>
          <p className="mt-1 max-w-2xl text-sm text-[var(--muted)]">{dataset.description}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge tone={connected ? "accent" : "warn"}>{availabilityLabel(dataset.availability)}</Badge>
          <Badge>{dataset.provenance_kind.replaceAll("_", " ")}</Badge>
          <Badge>{dataset.status}</Badge>
          <Link
            href={workspaceHref(workspace.slug, "data/quality")}
            className="text-sm text-[var(--accent)] hover:underline"
          >
            Lineage and quality
          </Link>
          <AttachToInvestigation
            payload={{
              kind: "dataset_version",
              dataset_id: dataset.id,
              version_id: dataset.current_version_id ?? undefined,
              title: dataset.name,
            }}
          />
        </div>
      </header>
      {dataset.warnings.map((warning) => (
        <p key={warning} className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {warning}
        </p>
      ))}
      <div className="flex flex-wrap gap-1 border-b border-[var(--border)]">
        {TABS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={`px-3 py-2 text-sm ${tab === item ? "border-b-2 border-[var(--accent)] font-medium" : "text-[var(--muted)]"}`}
          >
            {item}
          </button>
        ))}
      </div>
      {tab === "Overview" ? <OverviewTab dataset={dataset} /> : null}
      {tab === "Preview" ? (
        <PreviewTab workspaceId={workspace.id} dataset={dataset} versionId={versionId} connected={connected} />
      ) : null}
      {tab === "Schema" ? <SchemaTab workspaceId={workspace.id} datasetId={dataset.id} versionId={versionId} /> : null}
      {tab === "Profile" ? <ProfileTab workspaceId={workspace.id} datasetId={dataset.id} versionId={versionId} /> : null}
      {tab === "Contracts" ? (
        <ContractsTab workspaceId={workspace.id} dataset={dataset} canEdit={canEdit} connected={connected} />
      ) : null}
      {tab === "Versions" ? (
        <VersionsTab
          workspaceId={workspace.id}
          dataset={dataset}
          canEdit={canEdit}
          onChanged={load}
          onSelectVersion={setVersionId}
        />
      ) : null}
    </div>
  );
}

function OverviewTab({ dataset }: { dataset: DatasetDetail }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      {[
        ["Source", dataset.source_name],
        ["Format", dataset.format],
        ["Classification", dataset.classification],
        ["Records", formatUnknown(dataset.row_count)],
        ["Columns", formatUnknown(dataset.column_count)],
        ["Current version", formatUnknown(dataset.current_version_number)],
        ["Updated", dataset.updated_at],
        ["Fingerprint", dataset.current_version?.content_hash ?? "Unknown"],
      ].map(([label, value]) => (
        <div key={label} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
          <dt className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">{label}</dt>
          <dd className="mt-1 break-all text-sm">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function PreviewTab({
  workspaceId,
  dataset,
  versionId,
  connected,
}: {
  workspaceId: string;
  dataset: DatasetDetail;
  versionId?: string;
  connected: boolean;
}) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState("");
  const [filterColumn, setFilterColumn] = useState("");
  const [filterOp, setFilterOp] = useState("contains");
  const [filterValue, setFilterValue] = useState("");
  const [result, setResult] = useState<PreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const previewRequest = useRef(0);
  const run = useCallback(async () => {
    if (!connected) return;
    const requestId = ++previewRequest.current;
    setLoading(true);
    setError(null);
    try {
      const filters =
        filterColumn && filterOp
          ? [
              {
                column: filterColumn,
                operator: filterOp,
                value: ["is_null", "is_not_null"].includes(filterOp) ? undefined : filterValue,
              },
            ]
          : [];
      const body = await previewDataset(workspaceId, dataset.id, {
        version_id: versionId,
        page,
        page_size: 10,
        search: search || undefined,
        sort_by: sortBy || undefined,
        sort_dir: "asc",
        filters,
      });
      if (requestId === previewRequest.current) setResult(body);
    } catch (err: unknown) {
      if (requestId === previewRequest.current) setError(err instanceof ApiError ? err.message : "Preview failed.");
    } finally {
      if (requestId === previewRequest.current) setLoading(false);
    }
  }, [connected, dataset.id, filterColumn, filterOp, filterValue, page, search, sortBy, versionId, workspaceId]);

  useEffect(() => {
    void run();
    return () => { previewRequest.current += 1; };
  }, [run]);

  if (!connected) {
    return (
      <p className="text-sm text-[var(--muted)]">
        Preview is unavailable because this dataset is not connected. No rows are simulated.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <input
          value={search}
          onChange={(event) => {
            setPage(1);
            setSearch(event.target.value);
          }}
          placeholder="Search"
          className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
        />
        <select
          value={sortBy}
          onChange={(event) => setSortBy(event.target.value)}
          className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
        >
          <option value="">Sort…</option>
          {result?.columns.map((column) => (
            <option key={column} value={column}>
              {column}
            </option>
          ))}
        </select>
        <select
          value={filterColumn}
          onChange={(event) => setFilterColumn(event.target.value)}
          className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
        >
          <option value="">Filter column</option>
          {result?.columns.map((column) => (
            <option key={column} value={column}>
              {column}
            </option>
          ))}
        </select>
        <select
          value={filterOp}
          onChange={(event) => setFilterOp(event.target.value)}
          className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
        >
          {["eq", "neq", "contains", "gt", "lt", "is_null", "is_not_null"].map((op) => (
            <option key={op} value={op}>
              {op}
            </option>
          ))}
        </select>
        <input
          value={filterValue}
          onChange={(event) => setFilterValue(event.target.value)}
          placeholder="Value"
          className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
        />
      </div>
      {loading ? <p className="text-sm text-[var(--muted)]">Loading preview…</p> : null}
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      {result ? (
        <>
          <p className="text-xs text-[var(--muted)]">
            {result.total_rows} matching rows · source {formatUnknown(result.source_row_count)}
          </p>
          <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
                  {result.columns.map((column) => (
                    <th key={column} className="px-3 py-2">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.rows.length === 0 ? (
                  <tr>
                    <td colSpan={result.columns.length} className="px-3 py-6 text-center text-[var(--muted)]">
                      No rows match.
                    </td>
                  </tr>
                ) : (
                  result.rows.map((row, index) => (
                    <tr key={index} className="border-t border-[var(--border)]">
                      {result.columns.map((column) => (
                        <td key={column} className="px-3 py-1.5 whitespace-nowrap">
                          {row[column] === null || row[column] === undefined ? "—" : String(row[column])}
                        </td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          <div className="flex gap-2">
            <Button disabled={loading || page <= 1} onClick={() => setPage((value) => value - 1)}>
              Previous
            </Button>
            <Button
              disabled={loading || page * result.page_size >= result.total_rows}
              onClick={() => setPage((value) => value + 1)}
            >
              Next page
            </Button>
          </div>
        </>
      ) : null}
    </div>
  );
}

function SchemaTab({
  workspaceId,
  datasetId,
  versionId,
}: {
  workspaceId: string;
  datasetId: string;
  versionId?: string;
}) {
  const [columns, setColumns] = useState<ColumnSchema[]>([]);
  const [notes, setNotes] = useState<string | null>(null);
  useEffect(() => {
    fetchSchema(workspaceId, datasetId, versionId).then((response) => {
      setColumns(response.columns);
      setNotes(response.notes);
    });
  }, [datasetId, versionId, workspaceId]);
  return (
    <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
      {notes ? <p className="px-3 py-2 text-sm text-[var(--muted)]">{notes}</p> : null}
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
            {["Column", "Inferred type", "Original", "Origin", "Nullable", "Identifier", "Notes"].map((heading) => (
              <th key={heading} className="px-3 py-2">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {columns.map((column) => (
            <tr key={column.id} className="border-t border-[var(--border)]">
              <td className="px-3 py-2 font-medium">{column.name}</td>
              <td className="px-3 py-2">{column.inferred_type}</td>
              <td className="px-3 py-2">{column.original_type ?? "—"}</td>
              <td className="px-3 py-2">{column.inference_origin}</td>
              <td className="px-3 py-2">{column.nullable == null ? "Unknown" : column.nullable ? "Yes" : "No"}</td>
              <td className="px-3 py-2">{column.potential_identifier ? "Potential" : "—"}</td>
              <td className="px-3 py-2 text-xs text-[var(--muted)]">{column.inference_notes ?? column.description ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ProfileTab({
  workspaceId,
  datasetId,
  versionId,
}: {
  workspaceId: string;
  datasetId: string;
  versionId?: string;
}) {
  const [profile, setProfile] = useState<ProfileResponse | null>(null);
  useEffect(() => {
    fetchProfile(workspaceId, datasetId, versionId).then(setProfile);
  }, [datasetId, versionId, workspaceId]);
  if (!profile) return <p className="text-sm text-[var(--muted)]">Loading profile…</p>;
  if (profile.status !== "complete") {
    return <p className="text-sm text-[var(--muted)]">{profile.notes}</p>;
  }
  return (
    <div className="space-y-3">
      <p className="text-sm text-[var(--muted)]">{profile.notes}</p>
      <div className="grid gap-3 sm:grid-cols-4">
        {[
          ["Rows", formatUnknown(profile.row_count)],
          ["Missing values", formatUnknown(profile.missing_value_count)],
          ["Duplicate rows", formatUnknown(profile.duplicate_row_count)],
          ["Scope", `${profile.scope} · ${profile.statistics_kind}`],
        ].map(([label, value]) => (
          <div key={label} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
            <p className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">{label}</p>
            <p className="mt-1 text-sm font-medium">{value}</p>
          </div>
        ))}
      </div>
      <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
              {["Column", "Nulls", "Distinct", "Min", "Max", "Mean"].map((heading) => (
                <th key={heading} className="px-3 py-2">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {profile.columns.map((column) => (
              <tr key={column.column} className="border-t border-[var(--border)]">
                <td className="px-3 py-2">{column.column}</td>
                <td className="px-3 py-2">
                  {column.null_count}
                  {column.null_percentage != null ? ` (${(column.null_percentage * 100).toFixed(1)}%)` : ""}
                </td>
                <td className="px-3 py-2">{column.distinct_count}</td>
                <td className="px-3 py-2">{column.minimum == null ? "—" : String(column.minimum)}</td>
                <td className="px-3 py-2">{column.maximum == null ? "—" : String(column.maximum)}</td>
                <td className="px-3 py-2">{column.mean == null ? "—" : Number(column.mean).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ContractsTab({
  workspaceId,
  dataset,
  canEdit,
  connected,
}: {
  workspaceId: string;
  dataset: DatasetDetail;
  canEdit: boolean;
  connected: boolean;
}) {
  const [contracts, setContracts] = useState<ContractSummary[]>([]);
  const [name, setName] = useState("Structural baseline");
  const [column, setColumn] = useState("");
  const [kind, setKind] = useState("required_column");
  const [message, setMessage] = useState<string | null>(null);
  const [schema, setSchema] = useState<ColumnSchema[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const [contractResponse, schemaResponse] = await Promise.all([
        fetchContracts(workspaceId, dataset.id),
        fetchSchema(workspaceId, dataset.id),
      ]);
      setContracts(contractResponse.contracts);
      setSchema(schemaResponse.columns);
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Unable to load contracts.");
    }
  }, [dataset.id, workspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  useEffect(() => {
    if (!column && schema[0]) setColumn(schema[0].name);
  }, [column, schema]);

  async function create(event: FormEvent) {
    event.preventDefault();
    if (!column || !schema.some((item) => item.name === column) || saving) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await sendJson(`/api/v1/workspaces/${workspaceId}/datasets/${dataset.id}/contracts`, "POST", {
        name,
        rules: [{ kind, column }],
      });
      await reload();
      setMessage("Contract saved.");
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Unable to save contract.");
    } finally {
      setSaving(false);
    }
  }

  async function validate(contractId: string) {
    await sendJson(`/api/v1/workspaces/${workspaceId}/datasets/${dataset.id}/validate`, "POST", {
      contract_id: contractId,
    });
    reload();
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-[var(--muted)]">
        Structural contracts evaluate a dataset version. They do not repair or quarantine records.
        {!connected ? " Unconnected datasets return not-evaluated results." : ""}
      </p>
      {canEdit ? (
        <form onSubmit={create} className="flex flex-wrap items-end gap-2 rounded-lg border border-[var(--border)] p-3">
          <label className="text-xs">
            Name
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="mt-1 block h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2"
            />
          </label>
          <label className="text-xs">
            Column
            <select
              value={column}
              onChange={(event) => setColumn(event.target.value)}
              className="mt-1 block h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2"
            >
              {schema.map((item) => (
                <option key={item.id} value={item.name}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs">
            Rule
            <select
              value={kind}
              onChange={(event) => setKind(event.target.value)}
              className="mt-1 block h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2"
            >
              {["required_column", "expected_type", "non_null", "unique"].map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <Button variant="primary" type="submit" disabled={saving || !column || !schema.length}>
            Create contract
          </Button>
        </form>
      ) : null}
      {error ? <p role="alert" className="text-sm text-[var(--warn)]">{error}</p> : null}
      {message ? <p className="text-sm">{message}</p> : null}
      <ul className="space-y-2">
        {contracts.map((contract) => (
          <li key={contract.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="font-medium">
                {contract.name} · r{contract.revision}
              </p>
              {canEdit ? (
                <Button onClick={() => validate(contract.id)}>Validate</Button>
              ) : null}
            </div>
            <p className="mt-1 text-xs text-[var(--muted)]">{contract.rules.length} rule(s)</p>
            {contract.latest_validation ? (
              <pre className="mt-2 max-h-48 overflow-auto text-xs">
                {JSON.stringify(contract.latest_validation, null, 2)}
              </pre>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

function VersionsTab({
  workspaceId,
  dataset,
  canEdit,
  onChanged,
  onSelectVersion,
}: {
  workspaceId: string;
  dataset: DatasetDetail;
  canEdit: boolean;
  onChanged: () => Promise<void>;
  onSelectVersion: (id: string) => void;
}) {
  const [versions, setVersions] = useState<VersionSummary[]>([]);
  const [diff, setDiff] = useState<SchemaDiff | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => {
    fetchVersions(workspaceId, dataset.id).then((response) => setVersions(response.versions));
  }, [dataset.id, workspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get("file");
    if (!(file instanceof File) || !file.size) return;
    const form = new FormData();
    form.set("file", file);
    form.set("data_policy_acknowledged", "true");
    try {
      await addDatasetVersion(workspaceId, dataset.id, form);
      await onChanged();
      reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Version upload failed.");
    }
  }

  async function archiveToggle() {
    const action = dataset.status === "archived" ? "restore" : "archive";
    await sendJson(`/api/v1/workspaces/${workspaceId}/datasets/${dataset.id}/${action}`, "POST");
    await onChanged();
  }

  async function showDiff() {
    if (versions.length < 2) return;
    const left = versions[versions.length - 2];
    const right = versions[versions.length - 1];
    setDiff(await compareVersions(workspaceId, dataset.id, left.id, right.id));
  }

  return (
    <div className="space-y-3">
      {canEdit && dataset.availability !== "registered_not_connected" ? (
        <form onSubmit={upload} className="flex flex-wrap items-center gap-2">
          <input type="file" name="file" accept=".csv,.json,.parquet,.pq" />
          <Button variant="primary" type="submit">
            Register new version
          </Button>
        </form>
      ) : null}
      {canEdit ? (
        <Button onClick={archiveToggle}>{dataset.status === "archived" ? "Restore dataset" : "Archive dataset"}</Button>
      ) : null}
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <ul className="space-y-2">
        {versions.map((version) => (
          <li key={version.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p>
                Version {version.version_number}
                {version.is_current ? " · current" : ""}
              </p>
              <Button onClick={() => onSelectVersion(version.id)}>Inspect this version</Button>
            </div>
            <p className="mt-1 text-xs text-[var(--muted)]">
              {availabilityLabel(version.availability)} · records {formatUnknown(version.row_count)} · hash{" "}
              {version.content_hash ?? "unknown"}
            </p>
          </li>
        ))}
      </ul>
      {versions.length >= 2 ? (
        <Button onClick={showDiff}>Compare latest two schemas</Button>
      ) : null}
      {diff ? (
        <pre className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] p-3 text-xs">
          {JSON.stringify(diff, null, 2)}
        </pre>
      ) : null}
    </div>
  );
}
