import { useState } from "react";
import { confirmCommand, listPendingMessages, runCommand, speak } from "../api/client";
import type { PendingMessage } from "../types";
import { usePolling } from "../hooks/usePolling";
import "./MessagingPanel.css";
import { t } from "../i18n";

const POLL_INTERVAL_MS = 8000;

export function MessagingPanel(): JSX.Element {
  const [messages, setMessages] = useState<PendingMessage[]>([]);
  const [error, setError] = useState("");
  const [replyDrafts, setReplyDrafts] = useState<Record<number, string>>({});
  const [busyId, setBusyId] = useState<number | null>(null);

  async function refresh(): Promise<void> {
    try {
      setMessages(await listPendingMessages());
      setError("");
    } catch (err) {
      console.error("Failed to load pending messages:", err);
      setError(t("Не удалось загрузить сообщения."));
    }
  }

  usePolling(refresh, POLL_INTERVAL_MS);

  async function handleReadAloud(message: PendingMessage): Promise<void> {
    try {
      const spoken = await speak(message.text, "ru");
      if (spoken.audio_wav_base64) {
        const audio = new Audio(`data:audio/wav;base64,${spoken.audio_wav_base64}`);
        void audio.play();
      }
    } catch (err) {
      console.error("Failed to read the message aloud:", err);
      setError(t("Не удалось прочитать вслух."));
    }
  }

  async function handleReply(message: PendingMessage): Promise<void> {
    const text = (replyDrafts[message.id] ?? "").trim();
    if (!text) {
      return;
    }
    setBusyId(message.id);
    setError("");
    try {
      let response = await runCommand("messaging_reply", {
        message_id: message.id,
        text,
        expected_received_at: message.received_at,
      });
      if (response.status === "confirmation_required" && response.token) {
        response = await confirmCommand(response.token, true);
      }
      if (response.status === "failed") {
        setError(response.message || t("Не удалось отправить ответ."));
        return;
      }
      setMessages((current) => current.filter((m) => m.id !== message.id));
      setReplyDrafts((current) => {
        const next = { ...current };
        delete next[message.id];
        return next;
      });
    } catch (err) {
      console.error("Failed to send the reply:", err);
      setError(err instanceof Error ? err.message : t("Не удалось отправить ответ."));
    } finally {
      setBusyId(null);
    }
  }

  if (messages.length === 0 && !error) {
    return <></>;
  }

  return (
    <div className="section messaging-panel">
      <h3>{t("Сообщения")}</h3>
      {error && <p className="status-error">{error}</p>}
      {messages.map((message) => (
        <div key={message.id} className="messaging-panel__card">
          <p className="messaging-panel__from">{t("Пришло сообщение от ")}{message.sender_label}{t(" — прочитать вслух?")}</p>
          <p className="messaging-panel__text">{message.text}</p>
          <div className="row">
            <button type="button" onClick={() => void handleReadAloud(message)}>
              {t("Прочитать вслух")}
            </button>
          </div>
          <div className="row">
            <input
              type="text"
              value={replyDrafts[message.id] ?? ""}
              onChange={(event) =>
                setReplyDrafts((current) => ({ ...current, [message.id]: event.target.value }))
              }
              placeholder={t("Ответить...")}
            />
            <button
              type="button"
              onClick={() => void handleReply(message)}
              disabled={busyId === message.id || !(replyDrafts[message.id] ?? "").trim()}
            >
              {busyId === message.id ? "…" : t("Отправить")}
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
