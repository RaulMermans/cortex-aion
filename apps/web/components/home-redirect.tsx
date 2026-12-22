"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, fetchJson } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import type { BootstrapResponse } from "@/lib/types";
import { CreateWorkspaceDialog } from "@/components/workspaces/create-workspace-dialog";
import { DemoEntry } from "@/components/demo/demo-entry";
import { ProductMark } from "@/components/shell/product-mark";

export function HomeRedirect() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [empty, setEmpty] = useState(false);
  const [demoWorkspace, setDemoWorkspace] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchJson<BootstrapResponse>("/api/v1/bootstrap")
      .then((body) => {
        if (cancelled) return;
        if (body.public_demo && body.workspaces[0]) {
          setDemoWorkspace(body.workspaces[0].id);
          return;
        }
        if (body.default_workspace_slug) {
          router.replace(workspaceHref(body.default_workspace_slug, "overview"));
          return;
        }
        setEmpty(true);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Backend unavailable.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  if (demoWorkspace) return <DemoEntry workspaceId={demoWorkspace} />;
  if (error) {
    return (
      <main className="p-8">
        <h1 className="flex items-center gap-3 text-2xl font-semibold">
          <ProductMark size={36} />
          Cortex Aion
        </h1>
        <p role="alert" className="mt-4 max-w-lg rounded-md border border-[var(--warn-border)] bg-[var(--warn-bg)] px-3 py-2 text-sm">
          {error} Try again in a minute. When running locally, check that the API is started.
        </p>
      </main>
    );
  }
  if (empty) {
    return (
      <main className="p-8">
        <h1 className="flex items-center gap-3 text-2xl font-semibold">
          <ProductMark size={36} />
          Create your first workspace
        </h1>
        <p className="mt-2 text-sm text-[var(--muted)]">No active workspaces are available for this local identity.</p>
        <CreateWorkspaceDialog open onOpenChange={() => undefined} />
      </main>
    );
  }
  return <p className="p-8 text-sm text-[var(--muted)]">Opening workspace…</p>;
}
