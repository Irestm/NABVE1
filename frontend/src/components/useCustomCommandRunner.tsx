import { useCallback, useRef, useState } from "react";
import { confirmCommand, runCustomCommand } from "../api/client";
import { t } from "../i18n";
import type { CommandResponse } from "../types";
import { ConfirmDialog } from "./ConfirmDialog";

interface Question {
  id: string;
  title: string;
  message: string;
  token: string | null;
}

interface CustomCommandRunner {
  message: string;
  error: string;
  start: (id: string, title: string) => void;
  clear: () => void;
  dialog: JSX.Element | null;
}

export function useCustomCommandRunner(): CustomCommandRunner {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [question, setQuestion] = useState<Question | null>(null);
  const running = useRef(false);

  const clear = useCallback((): void => {
    setMessage("");
    setError("");
  }, []);

  async function run(id: string, title: string, send: () => Promise<CommandResponse>): Promise<void> {
    if (running.current) {
      return;
    }
    running.current = true;
    setBusy(true);
    clear();
    let next: Question | null = null;
    try {
      const response = await send();
      if (response.status === "confirmation_required") {
        next = { id, title, message: response.message, token: response.token ?? null };
      } else if (response.status === "failed") {
        setError(response.message || t("Не удалось выполнить «{label}».", { label: title }));
      } else {
        setMessage(response.message || t("Команда «{label}» выполнена.", { label: title }));
      }
    } catch (failure) {
      console.error(`Custom command ${id} failed:`, failure);
      setError(t("Не удалось выполнить «{label}».", { label: title }));
    } finally {
      running.current = false;
      setBusy(false);
      setQuestion(next);
    }
  }

  function start(id: string, title: string): void {
    void run(id, title, () => runCustomCommand(id, false));
  }

  function answer(approved: boolean): void {
    if (!question) {
      return;
    }
    const { id, title, token } = question;
    if (token !== null) {
      void run(id, title, () => confirmCommand(token, approved));
    } else if (approved) {
      void run(id, title, () => runCustomCommand(id, true));
    } else {
      setQuestion(null);
    }
  }

  const dialog = question && (
    <ConfirmDialog
      title={question.title}
      message={question.message}
      tone="neutral"
      confirmLabel={t("Выполнить")}
      busy={busy}
      onCancel={() => answer(false)}
      onConfirm={() => answer(true)}
    />
  );

  return { message, error, start, clear, dialog };
}
