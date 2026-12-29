import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { listPins, savePins } from "../api/quickPanel";
import type { StoredPin } from "../api/quickPanel";
import { t } from "../i18n";
import { PROBLEM_WORDS, kindOf, pageOf } from "./catalog";
import type { Page } from "./catalog";
import { QuickPanelContext } from "./context";
import type { QuickPanelState } from "./context";

const RETRY_MS = 3000;
const MAX_PINS = 40;

interface QuickPanelProviderProps {
  onNavigate: (page: Page) => void;
  children: ReactNode;
}

function samePins(left: StoredPin[], right: StoredPin[]): boolean {
  return (
    left.length === right.length &&
    left.every((pin, index) => pin.id === right[index]?.id && pin.title === right[index].title)
  );
}

export function QuickPanelProvider({ onNavigate, children }: QuickPanelProviderProps): JSX.Element {
  const [pins, setPins] = useState<StoredPin[] | null>(null);
  const [error, setError] = useState("");
  const [target, setTarget] = useState<string | null>(null);
  const latest = useRef<StoredPin[] | null>(null);
  const pendingTarget = useRef<string | null>(null);
  const queue = useRef<Promise<void>>(Promise.resolve());

  const reload = useCallback((): void => {
    queue.current = queue.current.then(async () => {
      const before = latest.current;
      try {
        const loaded = await listPins();
        if (latest.current === before) {
          latest.current = loaded;
          setPins(loaded);
        }
      } catch (failure) {
        console.error("Failed to load the quick panel:", failure);
      }
    });
  }, []);

  const commit = useCallback(
    (next: StoredPin[]): void => {
      latest.current = next;
      setPins(next);
      setError("");
      queue.current = queue.current.then(async () => {
        try {
          await savePins(next);
        } catch (failure) {
          console.error("Failed to save the quick panel:", failure);
          setError(t("Не удалось сохранить быстрый доступ."));
          reload();
        }
      });
    },
    [reload],
  );

  useEffect(() => {
    reload();
    window.addEventListener("focus", reload);
    return () => window.removeEventListener("focus", reload);
  }, [reload]);

  const loaded = pins !== null;
  useEffect(() => {
    if (loaded) {
      return undefined;
    }
    const timer = setInterval(reload, RETRY_MS);
    return () => clearInterval(timer);
  }, [loaded, reload]);

  const open = useCallback(
    (id: string): void => {
      const page = pageOf(id);
      if (!page) {
        return;
      }
      const next = kindOf(id) === "page" ? null : id;
      pendingTarget.current = next;
      setTarget(next);
      onNavigate(page);
    },
    [onNavigate],
  );

  const take = useCallback((id: string): boolean => {
    if (pendingTarget.current !== id) {
      return false;
    }
    pendingTarget.current = null;
    setTarget(null);
    return true;
  }, []);

  const toggle = useCallback(
    (pin: StoredPin): void => {
      const current = latest.current;
      if (!current) {
        return;
      }
      if (current.some((item) => item.id === pin.id)) {
        commit(current.filter((item) => item.id !== pin.id));
      } else if (current.length >= MAX_PINS) {
        setError(t("Можно закрепить не больше {count}.", { count: MAX_PINS }));
      } else {
        commit([...current, pin]);
      }
    },
    [commit],
  );

  const move = useCallback(
    (id: string, targetId: string): void => {
      const current = latest.current ?? [];
      const pin = current.find((item) => item.id === id);
      const index = current.findIndex((item) => item.id === targetId);
      if (!pin || index < 0 || id === targetId) {
        return;
      }
      const next = current.filter((item) => item.id !== id);
      next.splice(index, 0, pin);
      commit(next);
    },
    [commit],
  );

  const sync = useCallback(
    (kind: "set" | "script", items: { id: number; title: string }[]): void => {
      const current = latest.current;
      if (!current) {
        return;
      }
      const titles = new Map(items.map((item) => [`${kind}:${item.id}`, item.title]));
      const next = current.flatMap((pin) => {
        if (kindOf(pin.id) !== kind || pin.id === PROBLEM_WORDS.id) {
          return [pin];
        }
        const title = titles.get(pin.id);
        return title === undefined ? [] : [{ ...pin, title }];
      });
      if (!samePins(current, next)) {
        commit(next);
      }
    },
    [commit],
  );

  const value = useMemo<QuickPanelState>(
    () => ({ pins, error, target, open, take, toggle, move, sync }),
    [error, move, open, pins, sync, take, target, toggle],
  );
  return <QuickPanelContext.Provider value={value}>{children}</QuickPanelContext.Provider>;
}
