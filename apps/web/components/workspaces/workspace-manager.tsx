"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, sendJson } from "@/lib/api";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import type { WorkspaceDetail, WorkspaceSummary } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { CreateWorkspaceDialog } from "@/components/workspaces/create-workspace-dialog";

export function WorkspaceManager() {
  const router = useRouter();
  const { state, workspaces, archived, reload } = useWorkspaceContext();
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<WorkspaceSummary | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [confirmArchive, setConfirmArchive] = useState<WorkspaceSummary | null>(null);
  const [draftModules, setDraftModules] = useState<WorkspaceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const current = state.kind === "ready" ? state.workspace : null;

  async function saveMeta() {
    if (!editing) return;
    setError(null);
    try {
      await sendJson(`/api/v1/workspaces/${editing.id}`, "PATCH", { name, description });
      setEditing(null);
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Update failed.");
    }
  }

  async function archive(workspace: WorkspaceSummary) {
    setError(null);
    try {
      await sendJson(`/api/v1/workspaces/${workspace.id}/archive`, "POST");
      setConfirmArchive(null);
      await reload();
      if (current?.id === workspace.id) {
        const remaining = workspaces.filter((item) => item.id !== workspace.id && item.status === "active");
        if (remaining[0]) router.push(workspaceHref(remaining[0].slug, "overview"));
        else router.push("/");
      }
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Archive failed.");
    }
  }

  async function restore(workspace: WorkspaceSummary) {
    setError(null);
    try {
      await sendJson(`/api/v1/workspaces/${workspace.id}/restore`, "POST");
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Restore failed.");
    }
  }

  const moduleSource = draftModules ?? current;

  async function saveModules() {
    if (!moduleSource) return;
    setError(null);
    try {
      const enabled = moduleSource.modules.filter((item) => item.enabled).map((item) => item.id);
      await sendJson(`/api/v1/workspaces/${moduleSource.id}/configuration`, "PATCH", {
        enabled_modules: enabled,
      });
      setDraftModules(null);
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Configuration update failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Workspace management</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Edit metadata, module configuration, archive and restore. Workspaces are never permanently deleted in
            Sprint 02.
          </p>
        </div>
        <Button variant="primary" onClick={() => setCreating(true)}>
          Create workspace
        </Button>
      </div>
      {error ? (
        <p role="alert" className="rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}
      <section>
        <h2 className="mb-2 text-sm font-semibold">Active</h2>
        <ul className="space-y-2">
          {workspaces.map((workspace) => (
            <li key={workspace.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium">{workspace.name}</p>
                  <p className="text-xs text-[var(--muted)]">
                    {workspace.slug} · {workspace.industry}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    onClick={() => {
                      setEditing(workspace);
                      setName(workspace.name);
                      setDescription(workspace.description ?? "");
                    }}
                  >
                    Edit
                  </Button>
                  <Button
                    onClick={() => {
                      if (current && current.id === workspace.id) setDraftModules(current);
                    }}
                  >
                    Modules
                  </Button>
                  <Button variant="danger" onClick={() => setConfirmArchive(workspace)}>
                    Archive
                  </Button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </section>
      <section>
        <h2 className="mb-2 text-sm font-semibold">Archived</h2>
        {archived.length === 0 ? <p className="text-sm text-[var(--muted)]">No archived workspaces.</p> : null}
        <ul className="space-y-2">
          {archived.map((workspace) => (
            <li key={workspace.id} className="rounded-lg border border-[var(--border)] p-4">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="font-medium">{workspace.name}</p>
                  <Badge tone="muted">archived</Badge>
                </div>
                <Button onClick={() => void restore(workspace)}>Restore</Button>
              </div>
            </li>
          ))}
        </ul>
      </section>
      {moduleSource ? (
        <section className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
          <h2 className="text-sm font-semibold">Modules for {moduleSource.name}</h2>
          <ul className="mt-3 space-y-1">
            {moduleSource.modules.map((module) => (
              <li key={module.id} className="flex items-center justify-between text-sm">
                <span>{module.display_name}</span>
                <input
                  type="checkbox"
                  aria-label={`Enable ${module.display_name}`}
                  checked={module.enabled}
                  disabled={!module.configurable || Boolean(module.mandatory)}
                  onChange={(event) => {
                    const base = draftModules ?? current;
                    if (!base) return;
                    setDraftModules({
                      ...base,
                      modules: base.modules.map((item) =>
                        item.id === module.id ? { ...item, enabled: event.target.checked } : item,
                      ),
                    });
                  }}
                />
              </li>
            ))}
          </ul>
          <Button className="mt-3" variant="primary" onClick={() => void saveModules()}>
            Save module configuration
          </Button>
        </section>
      ) : null}
      {editing ? (
        <div className="rounded-lg border border-[var(--border)] p-4">
          <h3 className="text-sm font-semibold">Edit {editing.name}</h3>
          <label className="mt-3 block text-sm">
            Name
            <input
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </label>
          <label className="mt-3 block text-sm">
            Description
            <textarea
              className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
            />
          </label>
          <div className="mt-3 flex gap-2">
            <Button variant="primary" onClick={() => void saveMeta()}>
              Save
            </Button>
            <Button onClick={() => setEditing(null)}>Cancel</Button>
          </div>
        </div>
      ) : null}
      {confirmArchive ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Confirm archive"
        >
          <div className="max-w-md rounded-lg border border-[var(--border)] bg-[var(--surface)] p-5">
            <h3 className="text-lg font-semibold">Archive {confirmArchive.name}?</h3>
            <p className="mt-2 text-sm text-[var(--muted)]">
              Archived workspaces leave the selector and cannot be selected as active. They remain in management and
              can be restored. This is not permanent deletion.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <Button onClick={() => setConfirmArchive(null)}>Cancel</Button>
              <Button variant="danger" onClick={() => void archive(confirmArchive)}>
                Archive workspace
              </Button>
            </div>
          </div>
        </div>
      ) : null}
      <CreateWorkspaceDialog open={creating} onOpenChange={setCreating} onCreated={reload} />
    </div>
  );
}
