import { useEffect, useRef, useState } from "react";
import { Eraser } from "lucide-react";
import { usePolling } from "../hooks/usePolling";
import { clearConversation, confirmCommand, getConversation, sendTextQuery } from "../api/client";
import type { ConversationTurn } from "../types";
import "./TextChat.css";
import { interfaceLanguage, t } from "../i18n";

interface PendingConfirmation {
  token: string;
}

const REFRESH_INTERVAL_MS = 2000;

function startOfDay(iso: string): number {
  const date = new Date(iso);
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

function dayLabel(iso: string): string {
  const today = startOfDay(new Date().toISOString());
  const turnDay = startOfDay(iso);
  const dayMs = 24 * 60 * 60 * 1000;
  if (turnDay === today) {
    return t("Сегодня");
  }
  if (turnDay === today - dayMs) {
    return t("Вчера");
  }
  return new Date(iso).toLocaleDateString();
}

function timeLabel(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function TextChat(): JSX.Element {
  const [serverTurns, setServerTurns] = useState<ConversationTurn[]>([]);
  const [optimistic, setOptimistic] = useState<ConversationTurn[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<PendingConfirmation | null>(null);
  const logRef = useRef<HTMLDivElement | null>(null);
  const busyRef = useRef(false);

  async function refresh(): Promise<void> {
    try {
      const turns = await getConversation();
      setServerTurns(turns);
      setOptimistic([]);
    } catch (err) {
      console.error("Failed to load the conversation log:", err);
    }
  }

  usePolling(() => {
    if (!busyRef.current) {
      void refresh();
    }
  }, REFRESH_INTERVAL_MS);

  useEffect(() => {
    busyRef.current = sending || pending !== null;
  }, [sending, pending]);

  const turns = [...serverTurns, ...optimistic];

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [serverTurns, optimistic]);

  async function handleSend(): Promise<void> {
    const text = input.trim();
    if (!text || sending || pending) {
      return;
    }
    setOptimistic([{ timestamp: new Date().toISOString(), role: "user", text, source: "text" }]);
    setInput("");
    setSending(true);
    setError("");
    try {
      const response = await sendTextQuery(text, interfaceLanguage());
      setPending(response.status === "confirmation_required" && response.token ? { token: response.token } : null);
      await refresh();
    } catch (err) {
      console.error("Failed to send a text query:", err);
      setError(t("Не удалось отправить сообщение."));
    } finally {
      setSending(false);
    }
  }

  async function handleClearContext(): Promise<void> {
    if (!window.confirm(t("Очистить контекст диалога? Лента и короткая память ассистента будут стёрты."))) {
      return;
    }
    try {
      await clearConversation();
    } catch (err) {
      console.error("Failed to clear the conversation context:", err);
      setError(t("Не удалось очистить контекст."));
    }
    setServerTurns([]);
    setOptimistic([]);
    await refresh();
  }

  async function handleConfirm(approved: boolean): Promise<void> {
    if (!pending) {
      return;
    }
    setSending(true);
    setError("");
    let next: { token: string } | null = null;
    try {
      const response = await confirmCommand(pending.token, approved);
      if (response.status === "confirmation_required" && response.token) {
        next = { token: response.token };
      }
      if (response.status === "failed") {
        setError(response.message || t("Не удалось выполнить действие."));
      }
    } catch (err) {
      console.error("Failed to confirm a pending command:", err);
      setError(t("Не удалось подтвердить действие."));
    } finally {
      setPending(next);
      setSending(false);
      await refresh();
    }
  }

  return (
    <div className="text-chat">
      <div className="text-chat__toolbar">
        <button
          type="button"
          className="text-chat__context-clear"
          onClick={() => void handleClearContext()}
          disabled={sending}
          title={t("Очистить контекст диалога")}
        >
          <Eraser size={13} />
          {t("Контекст")}
        </button>
      </div>

      {error && <p className="status-error">{error}</p>}

      <div className="text-chat__log" ref={logRef}>
        {turns.length === 0 ? (
          <p className="status-detail">{t("Напишите команду или вопрос — ответ придёт текстом. Здесь же видно, что ассистент отвечал голосом.")}</p>
        ) : (
          turns.map((turn, index) => {
            const previous = turns[index - 1];
            const showDay = !previous || startOfDay(previous.timestamp) !== startOfDay(turn.timestamp);
            return (
              <div className="text-chat__turn" key={`${turn.timestamp}-${index}`}>
                {showDay && <p className="text-chat__day">{dayLabel(turn.timestamp)}</p>}
                <p className={`text-chat__message text-chat__message--${turn.role}`}>
                  <span className="text-chat__text">{turn.text}</span>
                  <span className="text-chat__time">{timeLabel(turn.timestamp)}</span>
                </p>
              </div>
            );
          })
        )}
      </div>

      {pending ? (
        <div className="row">
          <button className="danger" disabled={sending} onClick={() => void handleConfirm(true)}>
            {t("Подтвердить")}
          </button>
          <button disabled={sending} onClick={() => void handleConfirm(false)}>
            {t("Отмена")}
          </button>
        </div>
      ) : (
        <div className="row">
          <input
            type="text"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder={t("Например: открой стим")}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                void handleSend();
              }
            }}
          />
          <button onClick={() => void handleSend()} disabled={sending || !input.trim()}>
            {sending ? "…" : t("Отправить")}
          </button>
        </div>
      )}
    </div>
  );
}
