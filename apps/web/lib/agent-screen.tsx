"use client";

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { AgentResourceAttachment } from "@/lib/types";

export type AgentScreenState = {
  active_module: string;
  attachment: AgentResourceAttachment | null;
};

type AgentScreenValue = {
  screen: AgentScreenState;
  setScreen: (next: AgentScreenState) => void;
  detached: boolean;
  setDetached: (value: boolean) => void;
};

const AgentScreenContext = createContext<AgentScreenValue | null>(null);

export function AgentScreenProvider({ children }: { children: ReactNode }) {
  const [screen, setScreen] = useState<AgentScreenState>({ active_module: "overview", attachment: null });
  const [detached, setDetached] = useState(false);
  const value = useMemo(() => ({ screen, setScreen, detached, setDetached }), [screen, detached]);
  return <AgentScreenContext.Provider value={value}>{children}</AgentScreenContext.Provider>;
}

export function useAgentScreen() {
  const value = useContext(AgentScreenContext);
  if (!value) {
    throw new Error("useAgentScreen requires AgentScreenProvider");
  }
  return value;
}

export function AgentScreenSync({
  module,
  attachment,
}: {
  module: string;
  attachment?: AgentResourceAttachment | null;
}) {
  const { setScreen, setDetached } = useAgentScreen();
  const key = JSON.stringify(attachment ?? null);
  useEffect(() => {
    setDetached(false);
    setScreen({ active_module: module, attachment: attachment ?? null });
  }, [module, key, attachment, setScreen, setDetached]);
  return null;
}
