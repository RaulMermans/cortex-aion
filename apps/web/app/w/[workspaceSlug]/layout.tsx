"use client";

import { AppShell } from "@/components/shell/app-shell";
import { AgentScreenProvider } from "@/lib/agent-screen";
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
      <AgentScreenProvider>
        <AppShell>{children}</AppShell>
      </AgentScreenProvider>
    </WorkspaceProvider>
  );
}
