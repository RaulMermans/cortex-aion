"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AgentScreenSync } from "@/lib/agent-screen";
import { ApiError } from "@/lib/api";
import {
  createConnection,
  discoverAssets,
  fetchBindings,
  fetchConnection,
  fetchConnectionOperations,
  fetchConnections,
  inspectAsset,
  patchConnection,
  registerAsset,
  statusTone,
  verifyConnection,
} from "@/lib/integrations";
import { workspaceHref } from "@/lib/modules";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import type { BindingSummary, ConnectionDetail, ConnectionSummary, IntegrationAsset, IntegrationHubItem } from "@/lib/types";
import { fetchIntegrationHub } from "@/lib/customization";

export function ConnectionsApp({ route }: { route: string }) {
  const rest = route.replace(/^data\/connections\/?/, "");
  const segments = rest ? rest.split("/") : [];
  if (segments[0] === "new") return <ConnectionOnboard />;
  if (segments[0]) return <ConnectionDetailView connectionId={segments[0]} />;
  return <ConnectionsTable />;
}

function ConnectionsTable() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [connections, setConnections] = useState<ConnectionSummary[]>([]);
  const [search, setSearch] = useState("");
  const [provider, setProvider] = useState("all");
  const [status, setStatus] = useState("all");
  const [error, setError] = useState<string | null>(null);
  const [hub, setHub] = useState<IntegrationHubItem[]>([]);

  useEffect(() => {
    if (!workspace) return;
    fetchConnections(workspace.id, search)
      .then((payload) => setConnections(payload.connections))
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Unable to load connections."));
    fetchIntegrationHub(workspace.id)
      .then((payload) => setHub(payload.providers))
      .catch(() => setHub([]));
  }, [search, workspace]);

  const filtered = useMemo(
    () =>
      connections.filter((item) => {
        if (provider !== "all" && item.provider_type !== provider) return false;
        if (status !== "all" && item.status !== status) return false;
        return true;
      }),
    [connections, provider, status],
  );

  if (!workspace) return null;
  const canEdit = workspace.role === "owner" || workspace.role === "editor";

  return (
    <div className="space-y-5">
      <AgentScreenSync module="data.connections" />
      <PageHeader
        title="Integration Hub"
        description="Supported providers, observed connectivity and workspace connections. Status is never inferred from configuration alone."
        actions={
          <div className="flex items-center gap-2">
            <Link href={workspaceHref(workspace.slug, "automations")} className="text-sm text-[var(--muted)] hover:underline">
              Governance
            </Link>
            {canEdit ? (
              <Link href={workspaceHref(workspace.slug, "data/connections/new")}>
                <Button variant="primary">Add connection</Button>
              </Link>
            ) : null}
          </div>
        }
      />
      <div tabIndex={0} className="overflow-x-auto rounded-md border border-[var(--border)]">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
            <tr>
              {["Provider", "Capabilities", "Configuration", "Verified", "Last verification", "Workspace"].map((heading) => (
                <th key={heading} className="px-3 py-2 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {hub.map((item) => (
              <tr key={item.provider_type} className="border-t border-[var(--border)]">
                <td className="px-3 py-2">
                  <p className="font-medium">{item.display_name}</p>
                  <p className="text-xs text-[var(--muted)]">{item.restrictions[0]}</p>
                </td>
                <td className="px-3 py-2 text-[var(--muted)]">{item.supported_capabilities.join(", ")}</td>
                <td className="px-3 py-2">{item.configuration_status.replaceAll("_", " ")}</td>
                <td className="px-3 py-2">{item.verified_connectivity.replaceAll("_", " ")}</td>
                <td className="px-3 py-2 text-[var(--muted)]">
                  {item.last_verified_at ? item.last_verified_at.slice(0, 16).replace("T", " ") : "Never"}
                </td>
                <td className="px-3 py-2 text-[var(--muted)]">
                  {item.workspace_connections.length
                    ? item.workspace_connections.map((connection) => connection.name).join(", ")
                    : item.configuration_status === "not_configured"
                      ? item.setup_requirements[0]
                      : "No workspace connection"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2 className="text-sm font-semibold">Connections</h2>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col text-xs text-[var(--muted)]">
          Search
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="mt-1 h-9 w-64 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
            placeholder="Name or provider"
          />
        </label>
        <label className="flex flex-col text-xs text-[var(--muted)]">
          Provider
          <select
            value={provider}
            onChange={(event) => setProvider(event.target.value)}
            className="mt-1 h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
          >
            <option value="all">All</option>
            {Array.from(new Set(connections.map((item) => item.provider_type))).map((item) => (
              <option key={item} value={item}>
                {item.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col text-xs text-[var(--muted)]">
          Status
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className="mt-1 h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
          >
            <option value="all">All</option>
            {["unverified", "operational", "degraded", "unavailable", "disabled"].map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <div tabIndex={0} className="overflow-x-auto rounded-md border border-[var(--border)] bg-[var(--surface)]">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
            <tr>
              {["Connection", "Provider", "Status", "Access", "Last verified"].map((heading) => (
                <th key={heading} className="px-3 py-2 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-3 py-10">
                  <EmptyState title="No connections" description="Add an approved binding to start governed discovery. Unsupported providers are not shown as operational." />
                </td>
              </tr>
            ) : (
              filtered.map((item) => (
                <tr key={item.id} className="border-t border-[var(--border)] hover:bg-[var(--surface-2)]">
                  <td className="px-3 py-2">
                    <Link href={workspaceHref(workspace.slug, `data/connections/${item.id}`)} className="font-medium hover:underline">
                      {item.name}
                    </Link>
                    {item.labelled_synthetic ? (
                      <div className="text-[11px] text-[var(--muted)]">Synthetic fixture</div>
                    ) : null}
                  </td>
                  <td className="px-3 py-2 text-[var(--muted)]">{item.provider_type.replaceAll("_", " ")}</td>
                  <td className="px-3 py-2">
                    <Badge tone={statusTone(item.status)}>{item.status.replaceAll("_", " ")}</Badge>
                  </td>
                  <td className="px-3 py-2 text-[var(--muted)]">{item.agent_access ? "Agent allowed" : "Workspace only"}</td>
                  <td className="px-3 py-2 text-[var(--muted)]">
                    {item.last_verified_at ? item.last_verified_at.slice(0, 16).replace("T", " ") : "Never"}
                    {item.last_verified_stale ? " · stale" : ""}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ConnectionOnboard() {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [bindings, setBindings] = useState<BindingSummary[]>([]);
  const [bindingId, setBindingId] = useState("");
  const [name, setName] = useState("");
  const [resources, setResources] = useState<string[]>([]);
  const [agentAccess, setAgentAccess] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    fetchBindings()
      .then((payload) => {
        setBindings(payload.bindings.filter((item) => item.provider_type !== "foundry"));
      })
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Unable to load bindings."));
  }, []);

  const selected = bindings.find((item) => item.id === bindingId);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!workspace || !selected) return;
    setSaving(true);
    try {
      const created = await createConnection(workspace.id, {
        name,
        binding_id: selected.id,
        authorized_resources: resources.length ? resources : selected.eligible_resources,
        capabilities: selected.capabilities,
        agent_access: agentAccess,
      });
      window.location.href = workspaceHref(workspace.slug, `data/connections/${created.id}`);
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Unable to save the connection.");
      setSaving(false);
    }
  }

  if (!workspace) return null;

  return (
    <form className="mx-auto max-w-xl space-y-5" onSubmit={onSubmit}>
      <PageHeader
        title="Add connection"
        description="Choose an operator-approved binding. You cannot enter arbitrary URLs or credentials."
      />
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <label className="flex flex-col gap-1 text-sm">
        Approved binding
        <select
          required
          value={bindingId}
          onChange={(event) => {
            const next = bindings.find((item) => item.id === event.target.value);
            setBindingId(event.target.value);
            setResources(next?.eligible_resources ?? []);
            if (!name && next) setName(next.name);
          }}
          className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2"
        >
          <option value="">Select…</option>
          {bindings.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      {selected ? (
        <div className="space-y-2 rounded-md border border-[var(--border)] bg-[var(--surface)] p-3 text-sm">
          <p>Capabilities: {selected.capabilities.join(", ") || "none"}</p>
          <p>Eligible resources: {selected.eligible_resources.join(", ") || "none"}</p>
          {selected.compute_sensitive ? (
            <p className="text-[var(--warn)]">Queries through this binding may consume external compute. Verification does not start warehouses automatically.</p>
          ) : null}
          {selected.origin === "builtin" && selected.provider_type === "synthetic" ? (
            <p className="text-[var(--muted)]">This is an explicit synthetic fixture, not live Azure.</p>
          ) : null}
        </div>
      ) : null}
      <label className="flex flex-col gap-1 text-sm">
        Name
        <input required value={name} onChange={(event) => setName(event.target.value)} className="h-9 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2" />
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={agentAccess} onChange={(event) => setAgentAccess(event.target.checked)} />
        Allow Aion to use this connection through existing business tools
      </label>
      <p className="text-xs text-[var(--muted)]">Saving stores workspace settings only. Connectivity stays unverified until you run a check.</p>
      <div className="flex gap-2">
        <Button variant="primary" type="submit" disabled={saving || !selected}>
          Save connection
        </Button>
        <Link href={workspaceHref(workspace.slug, "data/connections")}>
          <Button>Cancel</Button>
        </Link>
      </div>
    </form>
  );
}

function ConnectionDetailView({ connectionId }: { connectionId: string }) {
  const { state } = useWorkspaceContext();
  const workspace = state.kind === "ready" ? state.workspace : null;
  const [detail, setDetail] = useState<ConnectionDetail | null>(null);
  const [assets, setAssets] = useState<IntegrationAsset[]>([]);
  const [inspected, setInspected] = useState<IntegrationAsset | null>(null);
  const [operations, setOperations] = useState<Record<string, unknown>[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [section, setSection] = useState<"overview" | "assets" | "activity">("overview");

  const load = useCallback(async () => {
    if (!workspace) return;
    const next = await fetchConnection(workspace.id, connectionId);
    setDetail(next);
  }, [connectionId, workspace]);

  useEffect(() => {
    load().catch((err: unknown) => setError(err instanceof ApiError ? err.message : "Connection unavailable."));
  }, [load]);

  if (!workspace) return null;
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
        {error}
      </p>
    );
  }
  if (!detail) return <p className="text-sm text-[var(--muted)]">Loading connection…</p>;
  const canEdit = workspace.role === "owner" || workspace.role === "editor";

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await load();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "The operation failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <Link href={workspaceHref(workspace.slug, "data/connections")} className="text-sm text-[var(--muted)] hover:underline">
        Connections
      </Link>
      <PageHeader
        title={detail.name}
        description={`${detail.provider_type.replaceAll("_", " ")} · configuration revision ${detail.configuration_revision}`}
        actions={
          <div className="flex flex-wrap gap-2">
            <Badge tone={statusTone(detail.status)}>{detail.status.replaceAll("_", " ")}</Badge>
            {detail.labelled_synthetic ? <Badge tone="muted">Synthetic</Badge> : null}
            {canEdit ? (
              <Button
                disabled={busy || !detail.enabled}
                onClick={() => run(() => verifyConnection(workspace.id, detail.id))}
              >
                Verify
              </Button>
            ) : null}
            {canEdit ? (
              <Button
                variant={detail.enabled ? "danger" : "primary"}
                disabled={busy}
                onClick={() => run(() => patchConnection(workspace.id, detail.id, { enabled: !detail.enabled }))}
              >
                {detail.enabled ? "Disable" : "Enable"}
              </Button>
            ) : null}
          </div>
        }
      />
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <div className="flex gap-1 border-b border-[var(--border)]">
        {(["overview", "assets", "activity"] as const).map((item) => (
          <button
            key={item}
            type="button"
            className={`px-3 py-2 text-sm capitalize ${section === item ? "border-b-2 border-[var(--accent)] font-medium" : "text-[var(--muted)]"}`}
            onClick={() => setSection(item)}
          >
            {item}
          </button>
        ))}
      </div>
      {section === "overview" ? (
        <dl className="divide-y divide-[var(--border)] rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm">
          {[
            ["Access", detail.agent_access ? "Workspace and Aion tools" : "Workspace only"],
            ["Authorized resources", detail.authorized_resources.join(", ") || "None"],
            ["Capabilities", detail.capabilities.join(", ") || "None"],
            ["Last verified", detail.last_verified_at ? `${detail.last_verified_at.replace("T", " ").slice(0, 19)}${detail.last_verified_stale ? " (stale)" : ""}` : "Not verified"],
            ["Binding", detail.binding.name],
          ].map(([label, value]) => (
            <div key={label} className="grid grid-cols-[10rem_1fr] gap-3 px-4 py-3">
              <dt className="text-[var(--muted)]">{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      ) : null}
      {section === "overview" && detail.readiness.length ? (
        <div className="overflow-x-auto" data-testid="capability-readiness">
          <table className="w-full text-left text-sm">
            <thead className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
              <tr>
                <th className="py-2 pr-3">Capability</th>
                <th className="pr-3">State</th>
                <th>Last observed</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {detail.readiness.map((item) => (
                <tr key={item.capability} className="border-t border-[var(--border)]">
                  <td className="py-2 pr-3">{item.capability.replaceAll("_", " ")}</td>
                  <td className="pr-3">
                    <Badge tone={statusTone(item.state)}>{item.state.replaceAll("_", " ")}</Badge>
                  </td>
                  <td className="pr-3 whitespace-nowrap text-[var(--muted)]">
                    {item.last_observed_at ? item.last_observed_at.slice(0, 16).replace("T", " ") : "Never"}
                    {item.stale ? " · stale" : ""}
                  </td>
                  <td className="text-[var(--muted)]">{item.notes ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {section === "overview" && detail.limitations.length ? (
        <ul className="list-disc space-y-1 pl-5 text-sm text-[var(--muted)]">
          {detail.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}
      {section === "assets" ? (
        <div className="space-y-3">
          <div className="flex gap-2">
            <Button
              disabled={busy || !detail.enabled}
              onClick={() =>
                run(async () => {
                  const payload = await discoverAssets(workspace.id, detail.id);
                  setAssets(payload.assets);
                })
              }
            >
              Discover authorized assets
            </Button>
            <Link href={workspaceHref(workspace.slug, "data/hub")}>
              <Button>Open Data Hub</Button>
            </Link>
          </div>
          {assets.length === 0 ? (
            <EmptyState title="No discovered assets" description="Discovery lists authorized metadata only. Nothing is registered until you choose an asset." />
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
                <tr>
                  <th className="py-2">Asset</th>
                  <th>Kind</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {assets.map((asset) => (
                  <tr key={asset.id} className="border-t border-[var(--border)]">
                    <td className="py-2">
                      {asset.name}
                      <div className="text-[11px] text-[var(--muted)]">{asset.qualified_name}</div>
                    </td>
                    <td>{asset.kind}</td>
                    <td className="text-right">
                      {asset.kind === "table" || asset.kind === "file" ? (
                        <Button
                          disabled={busy}
                          onClick={() =>
                            run(async () => {
                              setInspected(await inspectAsset(workspace.id, detail.id, asset.id));
                            })
                          }
                        >
                          Inspect
                        </Button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {inspected ? (
            <div className="space-y-2 rounded-md border border-[var(--border)] p-3 text-sm">
              <p className="font-medium">{inspected.qualified_name}</p>
              <p className="text-[var(--muted)]">{inspected.notes || "Inspected metadata. Registration does not publish ontology mappings."}</p>
              <ul className="text-[var(--muted)]">
                {(inspected.columns || []).map((column) => (
                  <li key={String(column.name)}>
                    {String(column.name)} · {String(column.type)}
                  </li>
                ))}
              </ul>
              {canEdit ? (
                <Button
                  variant="primary"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await registerAsset(workspace.id, detail.id, inspected.id, {
                        asset_id: inspected.id,
                        data_policy_acknowledged: true,
                      });
                      window.location.href = workspaceHref(workspace.slug, "data/hub");
                    })
                  }
                >
                  Register selected dataset
                </Button>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
      {section === "activity" ? (
        <div className="space-y-3">
          <Button
            disabled={busy || !detail.capabilities.includes("operations_observe") || !detail.enabled}
            onClick={() =>
              run(async () => {
                const payload = await fetchConnectionOperations(workspace.id, detail.id);
                setOperations(payload.runs ?? []);
              })
            }
          >
            Load operational observations
          </Button>
          <ul className="divide-y divide-[var(--border)] rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm">
            {detail.observations.map((item) => (
              <li key={item.id} className="px-4 py-3">
                {item.capability} · {item.outcome}
                <span className="block text-[11px] text-[var(--muted)]">
                  {item.observed_at.replace("T", " ").slice(0, 19)} {item.notes ?? ""}
                </span>
              </li>
            ))}
          </ul>
          {operations ? (
            <ul className="space-y-2 text-sm">
              {operations.map((item) => (
                <li key={String(item.run_id)} className="rounded-md border border-[var(--border)] px-3 py-2">
                  {String(item.name)} · {String(item.status)} · {String(item.run_id)}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
