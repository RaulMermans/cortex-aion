"use client";

import { AppShell } from "@/components/shell/app-shell";
import { WorkspaceProvider } from "@/lib/workspace-context";
import { use } from "react";

export default function WorkspaceLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ workspaceSlug: string }>;
}) {
  const { workspaceSlug } = use(params);
  return (
    <WorkspaceProvider slug={workspaceSlug}>
      <AppShell>{children}</AppShell>
    </WorkspaceProvider>
  );
}
