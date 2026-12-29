import { createContext, useContext, useEffect, useRef } from "react";
import type { StoredPin } from "../api/quickPanel";
import { keyOf } from "./catalog";

const EXPAND_MS = 320;

export type SyncedKind = "set" | "script" | "custom";

export interface SyncedItem {
  id: number | string;
  title: string;
}

export interface QuickPanelState {
  pins: StoredPin[] | null;
  error: string;
  target: string | null;
  open: (id: string) => void;
  take: (id: string) => boolean;
  toggle: (pin: StoredPin) => void;
  move: (id: string, targetId: string) => void;
  sync: (kind: SyncedKind, items: SyncedItem[]) => void;
}

export const QuickPanelContext = createContext<QuickPanelState | null>(null);

export function useQuickPanel(): QuickPanelState | null {
  return useContext(QuickPanelContext);
}

function matches(pattern: string, target: string): boolean {
  return pattern.endsWith(":") ? target.startsWith(pattern) : target === pattern;
}

export function usePinTarget(pattern: string, onOpen: (key: string) => void, ready = true): void {
  const panel = useQuickPanel();
  const handler = useRef(onOpen);
  const target = panel?.target ?? null;
  const take = panel?.take;

  useEffect(() => {
    handler.current = onOpen;
  });

  useEffect(() => {
    if (ready && take && target !== null && matches(pattern, target) && take(target)) {
      handler.current(keyOf(target));
    }
  }, [pattern, ready, take, target]);
}

export function useSyncPins(kind: SyncedKind, items: SyncedItem[] | null | undefined): void {
  const panel = useQuickPanel();
  const sync = panel?.sync;
  const loaded = panel !== null && panel.pins !== null;

  useEffect(() => {
    if (loaded && sync && items) {
      sync(kind, items);
    }
  }, [items, kind, loaded, sync]);
}

export function reveal(find: () => Element | null, block: ScrollLogicalPosition = "nearest"): void {
  setTimeout(() => {
    const element = find();
    if (!element) {
      return;
    }
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    element.scrollIntoView?.({ behavior: still ? "auto" : "smooth", block });
    element.animate?.(
      [{ outline: "2px solid var(--accent-blue)" }, { outline: "2px solid transparent" }],
      { duration: 1400, easing: "ease-in" },
    );
  }, EXPAND_MS);
}
