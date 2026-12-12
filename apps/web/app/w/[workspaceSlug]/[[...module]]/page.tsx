"use client";

import { use } from "react";
import { ModuleScreen } from "@/components/module-screen";
import { modulePathFromSegments } from "@/lib/modules";

export default function WorkspaceModulePage({
  params,
}: {
  params: Promise<{ workspaceSlug: string; module?: string[] }>;
}) {
  const resolved = use(params);
  return <ModuleScreen route={modulePathFromSegments(resolved.module)} />;
}
