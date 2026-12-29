import { useCallback, useEffect, useRef, useState } from "react";
import { createScript, deleteScript, getScript, listScripts, updateScript } from "../api/teleprompter";
import type { Script, ScriptSummary } from "../api/teleprompter";
import { prompterDesktop } from "./desktop";

const SAVE_DELAY_MS = 600;

export interface ScriptLibrary {
  scripts: ScriptSummary[] | null;
  current: Script | null;
  unsaved: boolean;
  load: () => Promise<void>;
  open: (scriptId: number) => Promise<void>;
  create: (title: string, content: string) => Promise<void>;
  remove: () => Promise<void>;
  edit: (patch: Partial<Pick<Script, "title" | "content">>) => void;
  save: () => Promise<void>;
}

function toSummary({ id, title, updated_at }: Script): ScriptSummary {
  return { id, title, updated_at };
}

export function useScripts(onSaveError: (failure: unknown) => void): ScriptLibrary {
  const [scripts, setScripts] = useState<ScriptSummary[] | null>(null);
  const [current, setCurrent] = useState<Script | null>(null);
  const [unsaved, setUnsaved] = useState(false);
  const latest = useRef<Script | null>(null);
  const pending = useRef(new Map<number, Script>());
  const savedTitles = useRef(new Map<number, string>());
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const show = useCallback((script: Script | null): void => {
    latest.current = script;
    setCurrent(script);
  }, []);

  const showSaved = useCallback(
    (script: Script): void => {
      savedTitles.current.set(script.id, script.title);
      show(script);
    },
    [show],
  );

  const save = useCallback(async (): Promise<void> => {
    clearTimeout(timer.current);
    const batch = [...pending.current.values()];
    pending.current.clear();
    const results = await Promise.allSettled(
      batch.map(async (script) => {
        try {
          const title = script.title.trim() ? script.title : (savedTitles.current.get(script.id) ?? script.title);
          const saved = await updateScript(script.id, title, script.content);
          savedTitles.current.set(saved.id, saved.title);
          setScripts((list) => list?.map((item) => (item.id === saved.id ? toSummary(saved) : item)) ?? null);
        } catch (failure) {
          if (!pending.current.has(script.id)) {
            pending.current.set(script.id, script);
          }
          throw failure;
        }
      }),
    );
    setUnsaved(pending.current.size > 0);
    const failed = results.find((result) => result.status === "rejected");
    if (failed) {
      throw failed.reason;
    }
  }, []);

  const scheduleSave = useCallback((): void => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => void save().catch(onSaveError), SAVE_DELAY_MS);
  }, [onSaveError, save]);

  const edit = useCallback(
    (patch: Partial<Pick<Script, "title" | "content">>): void => {
      if (!latest.current) {
        return;
      }
      const next = { ...latest.current, ...patch };
      show(next);
      pending.current.set(next.id, next);
      setUnsaved(true);
      prompterDesktop()?.send({ type: "script", script: next });
      scheduleSave();
    },
    [scheduleSave, show],
  );

  const open = useCallback(
    async (scriptId: number): Promise<void> => {
      await save();
      showSaved(await getScript(scriptId));
    },
    [save, showSaved],
  );

  const load = useCallback(async (): Promise<void> => {
    const list = await listScripts();
    setScripts(list);
    if (list[0]) {
      showSaved(await getScript(list[0].id));
    } else {
      show(null);
    }
  }, [show, showSaved]);

  const create = useCallback(
    async (title: string, content: string): Promise<void> => {
      await save();
      const script = await createScript(title, content);
      setScripts((list) => [toSummary(script), ...(list ?? [])]);
      showSaved(script);
    },
    [save, showSaved],
  );

  const remove = useCallback(async (): Promise<void> => {
    if (!latest.current) {
      return;
    }
    const { id } = latest.current;
    const edited = pending.current.get(id);
    pending.current.delete(id);
    try {
      await deleteScript(id);
    } catch (failure) {
      if (edited && !pending.current.has(id)) {
        pending.current.set(id, edited);
        scheduleSave();
      }
      throw failure;
    }
    pending.current.delete(id);
    setUnsaved(pending.current.size > 0);
    await load();
  }, [load, scheduleSave]);

  useEffect(
    () => () => {
      void save().catch((failure: unknown) => console.error("Failed to save the teleprompter script:", failure));
    },
    [save],
  );

  return { scripts, current, unsaved, load, open, create, remove, edit, save };
}
