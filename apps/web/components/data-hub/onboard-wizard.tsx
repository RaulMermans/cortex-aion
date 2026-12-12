"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { importDataset } from "@/lib/data-hub";
import { sendJson } from "@/lib/api";
import { workspaceHref, slugify } from "@/lib/modules";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import type { DatasetDetail } from "@/lib/types";

type Mode = "local_upload" | "azure_data_lake" | "azure_databricks";

export function OnboardWizard() {
  const router = useRouter();
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [step, setStep] = useState(1);
  const [mode, setMode] = useState<Mode>("local_upload");
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [classification, setClassification] = useState("internal");
  const [ack, setAck] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [lakeContainer, setLakeContainer] = useState("");
  const [lakePath, setLakePath] = useState("");
  const [catalog, setCatalog] = useState("");
  const [schemaName, setSchemaName] = useState("");
  const [table, setTable] = useState("");

  if (!workspace) return null;

  function onName(value: string) {
    setName(value);
    if (!slug) setSlug(slugify(value));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!ack) {
      setError("Acknowledge the data policy before registering a dataset.");
      return;
    }
    const current = workspace;
    if (!current) return;
    setBusy(true);
    try {
      if (mode === "local_upload") {
        if (!file) {
          setError("Choose a CSV, JSON or Parquet file.");
          setBusy(false);
          return;
        }
        const form = new FormData();
        form.set("name", name);
        form.set("slug", slug || slugify(name));
        form.set("description", description);
        form.set("classification", classification);
        form.set("data_policy_acknowledged", "true");
        form.set("file", file);
        const created = await importDataset(current.id, form);
        router.push(workspaceHref(current.slug, `data/hub/${created.id}`));
        return;
      }
      const created = await sendJson<DatasetDetail>(`/api/v1/workspaces/${current.id}/datasets`, "POST", {
        name,
        slug: slug || slugify(name),
        description,
        classification,
        format: "unknown",
        data_policy_acknowledged: true,
        source: {
          name: mode === "azure_databricks" ? table || name : name,
          description,
          source_type: mode,
          provider_kind: "external_reference",
          external:
            mode === "azure_data_lake"
              ? {
                  kind: "azure_data_lake",
                  logical_name: name,
                  container: lakeContainer || undefined,
                  relative_path: lakePath || undefined,
                  provider_configuration_ref: "unverified-local-reference",
                }
              : {
                  kind: "azure_databricks",
                  catalog: catalog || undefined,
                  schema: schemaName || undefined,
                  table: table || name,
                  provider_configuration_ref: "unverified-local-reference",
                },
        },
      });
      router.push(workspaceHref(current.slug, `data/hub/${created.id}`));
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Registration failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="mx-auto max-w-2xl space-y-5" onSubmit={submit}>
      <div>
        <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Register dataset</p>
        <h1 className="mt-1 text-2xl font-semibold">Onboard into {workspace.name}</h1>
      </div>
      <ol className="flex gap-2 text-xs text-[var(--muted)]">
        {["Source type", "Dataset", "File or reference", "Confirm"].map((label, index) => (
          <li
            key={label}
            className={`rounded-full border px-2 py-1 ${step === index + 1 ? "border-[var(--accent)] text-[var(--text)]" : "border-[var(--border)]"}`}
          >
            {index + 1}. {label}
          </li>
        ))}
      </ol>

      {step === 1 ? (
        <section className="space-y-3">
          {(
            [
              ["local_upload", "Upload local file", "CSV, JSON or Parquet. Stored in application-managed local storage."],
              [
                "azure_data_lake",
                "Azure Data Lake reference",
                "Registers a location. Connectivity is not implemented; no data is fetched.",
              ],
              [
                "azure_databricks",
                "Databricks table reference",
                "Registers catalog.schema.table metadata. The table is not queried.",
              ],
            ] as const
          ).map(([id, title, detail]) => (
            <button
              key={id}
              type="button"
              onClick={() => setMode(id)}
              className={`block w-full rounded-lg border p-4 text-left ${mode === id ? "border-[var(--accent)] bg-[var(--accent-bg)]" : "border-[var(--border)] bg-[var(--surface)]"}`}
            >
              <p className="font-medium">{title}</p>
              <p className="mt-1 text-sm text-[var(--muted)]">{detail}</p>
            </button>
          ))}
          <Button variant="primary" onClick={() => setStep(2)}>
            Continue
          </Button>
        </section>
      ) : null}

      {step === 2 ? (
        <section className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <label className="block text-sm">
            Name
            <input
              required
              value={name}
              onChange={(event) => onName(event.target.value)}
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
            />
          </label>
          <label className="block text-sm">
            Slug
            <input
              value={slug}
              onChange={(event) => setSlug(event.target.value)}
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
            />
          </label>
          <label className="block text-sm">
            Description
            <textarea
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
            />
          </label>
          <label className="block text-sm">
            Classification
            <select
              value={classification}
              onChange={(event) => setClassification(event.target.value)}
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
            >
              <option value="public">public</option>
              <option value="internal">internal</option>
              <option value="confidential">confidential</option>
              <option value="restricted">restricted</option>
            </select>
          </label>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" checked={ack} onChange={(event) => setAck(event.target.checked)} />
            I confirm this file or reference is authorized for this local workspace and I accept the data policy.
            Classification is not a substitute for access control. Original RetailSur academic files must not be uploaded.
          </label>
          <div className="flex gap-2">
            <Button onClick={() => setStep(1)}>Back</Button>
            <Button variant="primary" onClick={() => setStep(3)} disabled={!name || !ack}>
              Continue
            </Button>
          </div>
        </section>
      ) : null}

      {step === 3 ? (
        <section className="space-y-3">
          {mode === "local_upload" ? (
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDrag(true);
              }}
              onDragLeave={() => setDrag(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDrag(false);
                const next = event.dataTransfer.files[0];
                if (next) setFile(next);
              }}
              className={`rounded-lg border border-dashed p-8 text-center ${drag ? "border-[var(--accent)] bg-[var(--accent-bg)]" : "border-[var(--border)] bg-[var(--surface)]"}`}
            >
              <p className="text-sm">Drop a file or browse. CSV (UTF-8, comma/semicolon/tab), JSON array of flat objects, or Parquet.</p>
              <p className="mt-1 text-xs text-[var(--muted)]">Maximum 25 MB, 100,000 rows, 200 columns.</p>
              <input
                className="mt-4 text-sm"
                type="file"
                accept=".csv,.json,.parquet,.pq,text/csv,application/json"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
              {file ? <p className="mt-2 text-sm">{file.name} · {(file.size / 1024).toFixed(1)} KB</p> : null}
            </div>
          ) : mode === "azure_data_lake" ? (
            <div className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
              <p className="text-sm text-[var(--muted)]">No HTTP request is made. Do not paste secrets or signed URLs.</p>
              <label className="block text-sm">
                Container or logical location
                <input
                  value={lakeContainer}
                  onChange={(event) => setLakeContainer(event.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
                />
              </label>
              <label className="block text-sm">
                Relative path
                <input
                  value={lakePath}
                  onChange={(event) => setLakePath(event.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
                />
              </label>
            </div>
          ) : (
            <div className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
              <p className="text-sm text-[var(--muted)]">Databricks connectivity is not implemented in this sprint.</p>
              <label className="block text-sm">
                Catalog
                <input
                  value={catalog}
                  onChange={(event) => setCatalog(event.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
                />
              </label>
              <label className="block text-sm">
                Schema
                <input
                  value={schemaName}
                  onChange={(event) => setSchemaName(event.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
                />
              </label>
              <label className="block text-sm">
                Table
                <input
                  required
                  value={table}
                  onChange={(event) => setTable(event.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5"
                />
              </label>
            </div>
          )}
          <div className="flex gap-2">
            <Button onClick={() => setStep(2)}>Back</Button>
            <Button variant="primary" onClick={() => setStep(4)}>
              Continue
            </Button>
          </div>
        </section>
      ) : null}

      {step === 4 ? (
        <section className="space-y-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-sm">
            {mode === "local_upload"
              ? "The file will be validated, fingerprinted and stored under an application-generated identifier. Schema and profile are computed after registration."
              : "The reference will be stored as registered but not connected. Preview and profiling stay unavailable."}
          </p>
          <ul className="text-sm text-[var(--muted)]">
            <li>Name: {name}</li>
            <li>Slug: {slug || slugify(name)}</li>
            <li>Mode: {mode.replaceAll("_", " ")}</li>
            {file ? <li>File: {file.name}</li> : null}
          </ul>
          {error ? (
            <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
              {error}
            </p>
          ) : null}
          <div className="flex gap-2">
            <Button onClick={() => setStep(3)}>Back</Button>
            <Button variant="primary" type="submit" disabled={busy}>
              {busy ? "Registering…" : "Register dataset"}
            </Button>
          </div>
        </section>
      ) : null}
    </form>
  );
}
