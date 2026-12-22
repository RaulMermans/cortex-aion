"use client";

import { Sparkle } from "lucide-react";
import { useAgentScreen } from "@/lib/agent-screen";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { Button } from "@/components/ui/button";
import type { AgentResourceAttachment } from "@/lib/types";

/** Prepares a question for Aion about what is on screen. The person reviews and sends it. */
export function AskAion({
  prompt,
  label = "Ask Aion",
  attachment,
  variant = "secondary",
  className,
}: {
  prompt: string;
  label?: string;
  attachment?: AgentResourceAttachment;
  variant?: "primary" | "secondary" | "ghost";
  className?: string;
}) {
  const { ask } = useAgentScreen();
  const { state } = useWorkspaceContext();
  if (state.kind !== "ready" || !state.workspace.modules.some((item) => item.id === "agent" && item.enabled)) return null;
  return (
    <Button variant={variant} className={className} onClick={() => ask(prompt, attachment)}>
      <Sparkle className="size-3.5" aria-hidden />
      {label}
    </Button>
  );
}
