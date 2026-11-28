import { useCallback, useEffect, useRef, useState } from "react";
import type { DesignId } from "./types";

const HOLD_BEFORE_TRIGGER_MS = 2000;

export interface GojoEasterEggState {
  convergeTo: { x: number; y: number } | null;
  merged: boolean;
  notifyConverged: () => void;
}

export function useGojoEasterEgg(designId: DesignId): GojoEasterEggState {
  const [convergeTo, setConvergeTo] = useState<{ x: number; y: number } | null>(null);
  const [merged, setMerged] = useState(false);
  const holdTimeoutRef = useRef<number | null>(null);

  useEffect(() => {
    if (designId !== "eye") {
      return;
    }

    function clearHoldTimeout(): void {
      if (holdTimeoutRef.current !== null) {
        window.clearTimeout(holdTimeoutRef.current);
        holdTimeoutRef.current = null;
      }
    }

    function handleDown(event: MouseEvent): void {
      if (event.button !== 0) {
        return;
      }
      const { clientX, clientY } = event;
      clearHoldTimeout();
      holdTimeoutRef.current = window.setTimeout(() => {
        holdTimeoutRef.current = null;
        setMerged(false);
        setConvergeTo({ x: clientX, y: clientY });
      }, HOLD_BEFORE_TRIGGER_MS);
    }

    function handleUp(): void {
      clearHoldTimeout();
      setConvergeTo(null);
      setMerged(false);
    }

    window.addEventListener("mousedown", handleDown);
    window.addEventListener("mouseup", handleUp);
    return () => {
      clearHoldTimeout();
      window.removeEventListener("mousedown", handleDown);
      window.removeEventListener("mouseup", handleUp);
      setConvergeTo(null);
      setMerged(false);
    };
  }, [designId]);

  const notifyConverged = useCallback(() => setMerged(true), []);

  return { convergeTo, merged, notifyConverged };
}
