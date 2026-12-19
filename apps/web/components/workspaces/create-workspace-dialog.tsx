"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, fetchJson, sendJson } from "@/lib/api";
import { slugify, TEMPLATE_PRESETS, workspaceHref } from "@/lib/modules";
import type { ModuleDefinition, WorkspaceDetail, WorkspaceTemplate } from "@/lib/types";
import { fetchTemplates } from "@/lib/customization";
import { Button } from "@/components/ui/button";

const ICONS = ["building", "store", "hotel", "briefcase", "layers", "spark"] as const;
const COLORS = ["#0f766e", "#7c3aed", "#b45309", "#1d4ed8", "#be123c", "#365314"];

export function CreateWorkspaceDialog({
  open,
  onOpenChange,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated?: () => Promise<void> | void;
}) {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [industry, setIndustry] = useState("general");
  const [description, setDescription] = useState("");
  const [template, setTemplate] = useState<keyof typeof TEMPLATE_PRESETS>("general");
  const [icon, setIcon] = useState("building");
  const [accent, setAccent] = useState("#0f766e");
  const [modules, setModules] = useState<string[]>(TEMPLATE_PRESETS.general.modules);
  const [catalog, setCatalog] = useState<ModuleDefinition[]>([]);
  const [templates, setTemplates] = useState<WorkspaceTemplate[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (!open) return;
    setStep(1);
    setError(null);
    void fetchJson<{ modules: ModuleDefinition[] }>("/api/v1/modules").then((body) => {
      setCatalog(body.modules);
    });
    void fetchTemplates().then((body) => setTemplates(body.templates)).catch(() => setTemplates([]));
  }, [open]);

  useEffect(() => {
    if (!slugTouched) setSlug(slugify(name));
  }, [name, slugTouched]);

  useEffect(() => {
    const preset = TEMPLATE_PRESETS[template];
    setIndustry(preset.industry);
    if (template === "retail") {
      setModules(catalog.length ? catalog.map((item) => item.id) : [
        "overview",
        "intelligence",
        "customers",
        "commerce",
        "investigations",
        "data.hub",
        "data.connections",
        "data.ontology",
        "data.pipelines",
        "data.quality",
        "agent",
        "automations",
        "approvals",
        "settings",
      ]);
    } else {
      setModules(preset.modules);
    }
  }, [template, catalog]);

  const enabledSet = useMemo(() => new Set(modules), [modules]);

  if (!open) return null;

  async function create() {
    setPending(true);
    setError(null);
    try {
      const created = await sendJson<WorkspaceDetail>("/api/v1/workspaces", "POST", {
        name,
        slug,
        industry,
        description: description || undefined,
        kind: "general",
        template,
        visual: { icon, accent_color: accent, short_label: name.slice(0, 2).toUpperCase() },
        enabled_modules: modules,
      });
      await sendJson("/api/v1/preferences", "PATCH", { preferred_workspace_id: created.id });
      await onCreated?.();
      onOpenChange(false);
      router.push(workspaceHref(created.slug, "overview"));
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Could not create workspace.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Create workspace"
      onClick={() => onOpenChange(false)}
    >
      <div
        className="w-full max-w-xl rounded-lg border border-[var(--border)] bg-[var(--surface)] p-5 shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">New workspace · step {step} of 4</p>
        <h2 className="mt-1 text-lg font-semibold">Create a business workspace</h2>
        {step === 1 ? (
          <div className="mt-4 space-y-3">
            <label className="block text-sm">
              Name
              <input
                className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
                value={name}
                onChange={(event) => setName(event.target.value)}
                required
              />
            </label>
            <label className="block text-sm">
              Slug
              <input
                className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 font-mono text-sm"
                value={slug}
                onChange={(event) => {
                  setSlugTouched(true);
                  setSlug(event.target.value);
                }}
              />
            </label>
            <label className="block text-sm">
              Industry
              <input
                className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
                value={industry}
                onChange={(event) => setIndustry(event.target.value)}
              />
            </label>
            <label className="block text-sm">
              Description
              <textarea
                className="mt-1 w-full rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
                rows={3}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </label>
            <div className="flex flex-wrap gap-2">
              {ICONS.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={`rounded border px-2 py-1 text-xs ${icon === item ? "border-[var(--accent)]" : "border-[var(--border)]"}`}
                  onClick={() => setIcon(item)}
                >
                  {item}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {COLORS.map((color) => (
                <button
                  key={color}
                  type="button"
                  aria-label={`Accent ${color}`}
                  className="size-6 rounded-full border border-[var(--border)]"
                  style={{ background: color, outline: accent === color ? "2px solid var(--text)" : undefined }}
                  onClick={() => setAccent(color)}
                />
              ))}
            </div>
          </div>
        ) : null}
        {step === 2 ? (
          <ul className="mt-4 space-y-2">
            {(templates.length
              ? templates.map((item) => ({
                  id: item.id,
                  label: item.id === "blank" ? "Blank workspace" : item.id === "general" ? "General business" : item.name,
                  description: item.description,
                }))
              : Object.entries(TEMPLATE_PRESETS).map(([id, preset]) => ({
                  id,
                  label: preset.label,
                  description: preset.description,
                }))
            ).map((preset) => (
              <li key={preset.id}>
                <button
                  type="button"
                  onClick={() => setTemplate(preset.id as keyof typeof TEMPLATE_PRESETS)}
                  className={`w-full rounded-md border px-3 py-3 text-left ${template === preset.id ? "border-[var(--accent)] bg-[var(--accent-bg)]" : "border-[var(--border)]"}`}
                >
                  <span className="font-medium">{preset.label}</span>
                  <span className="mt-1 block text-sm text-[var(--muted)]">{preset.description}</span>
                </button>
              </li>
            ))}
          </ul>
        ) : null}
        {step === 3 ? (
          <ul className="mt-4 max-h-72 space-y-1 overflow-auto">
            {catalog.map((module) => (
              <li key={module.id} className="flex items-center justify-between rounded px-2 py-1.5 text-sm">
                <span>
                  {module.display_name}
                  {module.always_available ? (
                    <span className="ml-2 text-[11px] text-[var(--muted)]">required</span>
                  ) : null}
                </span>
                <input
                  type="checkbox"
                  checked={enabledSet.has(module.id) || module.always_available}
                  disabled={!module.configurable}
                  onChange={(event) => {
                    setModules((current) =>
                      event.target.checked
                        ? [...current, module.id]
                        : current.filter((id) => id !== module.id),
                    );
                  }}
                />
              </li>
            ))}
          </ul>
        ) : null}
        {step === 4 ? (
          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-[var(--muted)]">Name</dt>
              <dd>{name}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[var(--muted)]">Slug</dt>
              <dd className="font-mono">{slug}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[var(--muted)]">Template</dt>
              <dd>{TEMPLATE_PRESETS[template].label}</dd>
            </div>
            <div>
              <dt className="text-[var(--muted)]">Modules</dt>
              <dd className="mt-1 text-[var(--muted)]">
                {modules
                  .map((id) => catalog.find((item) => item.id === id)?.display_name ?? id)
                  .join(", ")}
              </dd>
            </div>
          </dl>
        ) : null}
        {error ? (
          <p role="alert" className="mt-3 rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
            {error}
          </p>
        ) : null}
        <div className="mt-5 flex justify-between">
          <Button onClick={() => (step === 1 ? onOpenChange(false) : setStep((value) => value - 1))}>
            {step === 1 ? "Cancel" : "Back"}
          </Button>
          {step < 4 ? (
            <Button
              variant="primary"
              disabled={step === 1 && (name.trim().length < 2 || slug.trim().length < 2)}
              onClick={() => setStep((value) => value + 1)}
            >
              Continue
            </Button>
          ) : (
            <Button variant="primary" disabled={pending} onClick={() => void create()}>
              {pending ? "Creating…" : "Create workspace"}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
