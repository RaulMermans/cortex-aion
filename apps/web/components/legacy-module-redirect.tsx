"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { fetchJson } from "@/lib/api";
import { workspaceHref } from "@/lib/modules";
import type { BootstrapResponse } from "@/lib/types";

export function LegacyModuleRedirect({ route }: { route: string }) {
  const router = useRouter();
  useEffect(() => {
    fetchJson<BootstrapResponse>("/api/v1/bootstrap")
      .then((body) => {
        const slug = body.default_workspace_slug ?? body.workspaces[0]?.slug;
        if (slug) router.replace(workspaceHref(slug, route));
        else router.replace("/");
      })
      .catch(() => router.replace("/"));
  }, [route, router]);
  return <p className="text-sm text-[var(--muted)]">Redirecting to the active workspace…</p>;
}
