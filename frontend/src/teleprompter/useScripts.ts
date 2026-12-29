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
  const pending = useRef<Script | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const show = useCallback((script: Script | null): void => {
    latest.current = script;
    setCurrent(script);
  }, []);

  const save = useCallback(async (): Promise<void> => {
    clearTimeout(timer.current);
    const script = pending.current;
    if (!script || !script.title.trim()) {
      return;
    }
    pending.current = null;
    try {
      const saved = await updateScript(script.id, script.title, script.content);
      setScripts((list) => list?.map((item) => (item.id === saved.id ? toSummary(saved) : item)) ?? null);
      setUnsaved(pending.current !== null);
    } catch (failure) {
      pending.current ??= script;
      throw failure;
    }
  }, []);

  const edit = useCallback(
    (patch: Partial<Pick<Script, "title" | "content">>): void => {
      if (!latest.current) {
        return;
      }
      const next = { ...latest.current, ...patch };
      show(next);
      pending.current = next;
      setUnsaved(true);
      prompterDesktop()?.send({ type: "script", script: next });
      clearTimeout(timer.current);
      timer.current = setTimeout(() => void save().catch(onSaveError), SAVE_DELAY_MS);
    },
    [onSaveError, save, show],
  );

  const open = useCallback(
    async (scriptId: number): Promise<void> => {
      await save();
      show(await getScript(scriptId));
    },
    [save, show],
  );

  const load = useCallback(async (): Promise<void> => {
    const list = await listScripts();
    setScripts(list);
    show(list[0] ? await getScript(list[0].id) : null);
  }, [show]);

  const create = useCallback(
    async (title: string, content: string): Promise<void> => {
      await save();
      const script = await createScript(title, content);
      setScripts((list) => [toSummary(script), ...(list ?? [])]);
      show(script);
    },
    [save, show],
  );

  const remove = useCallback(async (): Promise<void> => {
    if (!latest.current) {
      return;
    }
    clearTimeout(timer.current);
    pending.current = null;
    setUnsaved(false);
    await deleteScript(latest.current.id);
    await load();
  }, [load]);

  useEffect(
    () => () => {
      void save().catch((failure: unknown) => console.error("Failed to save the teleprompter script:", failure));
    },
    [save],
  );

  return { scripts, current, unsaved, load, open, create, remove, edit, save };
}
