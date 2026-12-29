import { useCallback, useRef, useState } from "react";
import { t } from "../../i18n";

interface Task {
  busy: boolean;
  error: string;
  run: (work: () => Promise<void>) => Promise<void>;
}

export function useTask(): Task {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const running = useRef(false);

  const run = useCallback(async (work: () => Promise<void>): Promise<void> => {
    if (running.current) {
      return;
    }
    running.current = true;
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (failure) {
      console.error("Flashcards request failed:", failure);
      setError(failure instanceof Error ? failure.message : t("Что-то пошло не так."));
    } finally {
      running.current = false;
      setBusy(false);
    }
  }, []);

  return { busy, error, run };
}
