"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { AgentResourceAttachment } from "@/lib/types";

export type AgentScreenState = {
  active_module: string;
  attachment: AgentResourceAttachment | null;
};

type AgentScreenValue = {
  screen: AgentScreenState;
  setScreen: (next: AgentScreenState) => void;
  /** What Aion will receive with the next message. */
  attachment: AgentResourceAttachment | null;
  detached: boolean;
  setDetached: (value: boolean) => void;
  panelOpen: boolean;
  setPanelOpen: (value: boolean) => void;
  draft: { id: number; text: string } | null;
  /** Opens Aion with a question ready to edit. Nothing is sent until the person sends it. */
  ask: (text: string, attachment?: AgentResourceAttachment) => void;
};

const AgentScreenContext = createContext<AgentScreenValue | null>(null);

export function AgentScreenProvider({ children }: { children: ReactNode }) {
  const [screen, setScreen] = useState<AgentScreenState>({ active_module: "overview", attachment: null });
  const [pinned, setPinned] = useState<AgentResourceAttachment | null>(null);
  const [detached, setDetachedState] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const [draft, setDraft] = useState<AgentScreenValue["draft"]>(null);

  const ask = useCallback((text: string, attachment?: AgentResourceAttachment) => {
    setPinned(attachment ?? null);
    setDetachedState(false);
    setDraft((current) => ({ id: (current?.id ?? 0) + 1, text }));
    setPanelOpen(true);
  }, []);
  const setDetached = useCallback((value: boolean) => {
    setDetachedState(value);
    if (value) setPinned(null);
  }, []);
  const show = useCallback((next: AgentScreenState) => {
    setScreen((current) => {
      // A selected observation belongs to its page, but follows the person to the full conversation.
      if (current.active_module !== next.active_module && next.active_module !== "agent") {
        setPinned(null);
        setDetachedState(false);
        setDraft(null);
      }
      return next;
    });
  }, []);

  const attachment = detached ? null : (pinned ?? screen.attachment);
  const value = useMemo(
    () => ({ screen, setScreen: show, attachment, detached, setDetached, panelOpen, setPanelOpen, draft, ask }),
    [screen, show, attachment, detached, setDetached, panelOpen, draft, ask],
  );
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
  const { setScreen } = useAgentScreen();
  const key = JSON.stringify(attachment ?? null);
  useEffect(() => {
    setScreen({ active_module: module, attachment: JSON.parse(key) as AgentResourceAttachment | null });
  }, [module, key, setScreen]);
  return null;
}
