import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { createBackup, getBackups, restoreBackup, type Backup, type BackupKind } from "../api/backups";
import { ConfirmDialog } from "./ConfirmDialog";
import "./BackupsPanel.css";
import { interfaceLocale, phrase, show, t } from "../i18n";
import type { Phrase } from "../i18n";

const RESTART_POLL_MS = 2000;
const RESTART_TIMEOUT_MS = 120000;

const DATABASE_LABELS: Record<string, Phrase> = {
  assistant: phrase("Основная база"),
  english_learning: phrase("Обучение"),
  ai_bridge_state: phrase("Состояние провайдеров ИИ"),
};

const KIND_LABELS: Record<BackupKind, Phrase> = {
  manual: phrase("создана вами"),
  migration: phrase("перед обновлением"),
  before_restore: phrase("перед восстановлением"),
};

type Phase = "idle" | "creating" | "restoring" | "restored";

function databaseLabel(backup: Backup): string {
  return show(DATABASE_LABELS[backup.database] ?? backup.database);
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString(interfaceLocale(), { dateStyle: "medium", timeStyle: "short" });
}

function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? t("{value} КБ", { value: Math.ceil(bytes / 1024) }) : t("{value} МБ", { value: (bytes / 1024 / 1024).toFixed(1) });
}

function errorText(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export function BackupsPanel(): JSX.Element {
  const [backups, setBackups] = useState<Backup[] | null>(null);
  const [selected, setSelected] = useState<Backup | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    getBackups()
      .then((overview) => {
        if (mounted.current) {
          setBackups(overview.backups);
        }
      })
      .catch((err: unknown) => {
        console.error("Failed to load backups:", err);
        if (mounted.current) {
          setError(t("Не удалось загрузить список копий."));
        }
      });
    return () => {
      mounted.current = false;
    };
  }, []);

  async function handleCreate(): Promise<void> {
    setPhase("creating");
    setError("");
    setNotice("");
    try {
      setBackups((await createBackup()).backups);
      setNotice(t("Копия создана."));
    } catch (err) {
      console.error("Failed to create a backup:", err);
      setError(errorText(err, t("Не удалось создать копию.")));
    } finally {
      setPhase("idle");
    }
  }

  async function waitForResult(restoreId: string): Promise<void> {
    const deadline = Date.now() + RESTART_TIMEOUT_MS;
    while (mounted.current && Date.now() < deadline) {
      await new Promise((resolve) => window.setTimeout(resolve, RESTART_POLL_MS));
      const overview = await getBackups().catch(() => null);
      if (overview?.last_restore?.restore_id !== restoreId) {
        continue;
      }
      setBackups(overview.backups);
      if (overview.last_restore.error) {
        throw new Error(t("База не восстановлена: {error}", { error: overview.last_restore.error }));
      }
      setNotice(t("База восстановлена. Обновите окно, чтобы увидеть данные из копии."));
      setPhase("restored");
      return;
    }
    throw new Error(t("Ассистент ещё не запустился. Перезапустите приложение."));
  }

  async function handleRestore(backup: Backup): Promise<void> {
    setSelected(null);
    setPhase("restoring");
    setError("");
    setNotice("");
    try {
      const accepted = await restoreBackup(backup.name);
      if (!accepted.restarting) {
        setNotice(t("Перезапустите приложение: база восстановится при запуске."));
        setPhase("idle");
        return;
      }
      await waitForResult(accepted.restore_id);
    } catch (err) {
      console.error("Failed to restore a backup:", err);
      setError(errorText(err, t("Не удалось восстановить базу.")));
      setPhase("idle");
    }
  }

  const busy = phase === "creating" || phase === "restoring";

  return (
    <div className="settings-panel__profile">
      <div className="settings-panel__field">
        <span className="settings-panel__label">{t("Резервные копии базы")}</span>
        <p className="status-detail">
          {t("Копии создаются перед обновлением базы и по кнопке. Хранятся на этом компьютере, по пять последних каждого вида. Фото, записи встреч и ключи в них не входят.")}
        </p>
        <div className="row">
          <button type="button" disabled={busy} onClick={() => void handleCreate()}>
            {phase === "creating" ? t("Создаю…") : t("Создать копию")}
          </button>
        </div>
        {error && <p className="status-error">{error}</p>}
        {phase === "restoring" && <p className="status-detail">{t("Восстанавливаю базу, ассистент перезапускается…")}</p>}
        {notice && <p className="settings-panel__success">{notice}</p>}
        {phase === "restored" && (
          <div className="row">
            <button type="button" onClick={() => window.location.reload()}>
              {t("Обновить окно")}
            </button>
          </div>
        )}
        {backups?.length === 0 && <p className="status-detail">{t("Копий пока нет.")}</p>}
        {backups && backups.length > 0 && (
          <ul className="backups__list">
            {backups.map((backup) => (
              <li key={backup.name} className="backups__item">
                <span className="backups__info">
                  <span>
                    {databaseLabel(backup)} · {formatDate(backup.created_at)}
                  </span>
                  <span className="backups__meta">
                    {t(KIND_LABELS[backup.kind])}, {formatSize(backup.size_bytes)}
                  </span>
                </span>
                <button type="button" disabled={busy} onClick={() => setSelected(backup)}>
                  {t("Восстановить")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {selected &&
        createPortal(
          <ConfirmDialog
            title={t("Восстановить базу?")}
            message={t("{databaseLabel} вернётся к состоянию на {formatDate}. Всё, что добавлено позже, из неё исчезнет. Текущая база сначала сохранится отдельной копией. Ассистент перезапустится.", { databaseLabel: databaseLabel(selected), formatDate: formatDate(selected.created_at) })}
            confirmLabel={t("Восстановить")}
            onConfirm={() => void handleRestore(selected)}
            onCancel={() => setSelected(null)}
          />,
          document.body,
        )}
    </div>
  );
}
