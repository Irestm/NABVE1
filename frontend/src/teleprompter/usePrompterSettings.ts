import { useCallback, useEffect, useRef, useState } from "react";
import { getPrompterSettings, savePrompterSettings } from "../api/teleprompter";
import type { PrompterSettings } from "../api/teleprompter";
import { prompterDesktop } from "./desktop";

const SAVE_DELAY_MS = 400;

export type SettingsPatch = Partial<PrompterSettings>;

interface SharedSettings {
  settings: PrompterSettings | null;
  error: string;
  update: (patch: SettingsPatch) => void;
  flush: () => Promise<void>;
  reload: () => Promise<void>;
}

export function usePrompterSettings(): SharedSettings {
  const [settings, setSettings] = useState<PrompterSettings | null>(null);
  const [error, setError] = useState("");
  const current = useRef<PrompterSettings | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const accept = useCallback((next: PrompterSettings): void => {
    current.current = next;
    setSettings(next);
  }, []);

  const fail = useCallback((failure: unknown): void => {
    console.error("Teleprompter settings request failed:", failure);
    setError(failure instanceof Error ? failure.message : String(failure));
  }, []);

  const reload = useCallback(async (): Promise<void> => {
    try {
      accept(await getPrompterSettings());
      setError("");
    } catch (failure) {
      fail(failure);
    }
  }, [accept, fail]);

  const flush = useCallback(async (): Promise<void> => {
    if (timer.current === null || !current.current) {
      return;
    }
    clearTimeout(timer.current);
    timer.current = null;
    try {
      await savePrompterSettings(current.current);
      setError("");
    } catch (failure) {
      fail(failure);
    }
  }, [fail]);

  const update = useCallback(
    (patch: SettingsPatch): void => {
      if (!current.current) {
        return;
      }
      const next = { ...current.current, ...patch };
      accept(next);
      prompterDesktop()?.send({ type: "settings", settings: next });
      if (timer.current !== null) {
        clearTimeout(timer.current);
      }
      timer.current = setTimeout(() => void flush(), SAVE_DELAY_MS);
    },
    [accept, flush],
  );

  useEffect(() => {
    void reload();
    const unsubscribe = prompterDesktop()?.onMessage((message) => {
      if (message.type === "settings") {
        accept(message.settings);
      }
    });
    return () => {
      unsubscribe?.();
      void flush();
    };
  }, [accept, flush, reload]);

  return { settings, error, update, flush, reload };
}
