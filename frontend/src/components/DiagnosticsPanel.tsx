import { useState } from "react";
import {
  createDiagnosticsReport,
  getDiagnostics,
  type DiagnosticsOverview,
  type ServiceHealth,
  type ServiceState,
} from "../api/diagnostics";
import { usePolling } from "../hooks/usePolling";
import "./DiagnosticsPanel.css";

const POLL_INTERVAL_MS = 5000;
const RELEASE_URL_DELAY_MS = 10000;

const SERVICE_LABELS: Record<string, string> = {
  voice_loop: "Голосовое управление",
  reminder_checker: "Напоминания",
  delayed_command_runner: "Отложенные команды",
  hardware_monitor: "Наблюдение за нагрузкой",
  recording_processor: "Обработка записей встреч",
  recording_transcriber: "Расшифровка встреч",
  messaging_snooze_checker: "Отложенные сообщения",
  gmail_poller: "Почта Gmail",
  plugin_gap_promotion: "Предложения плагинов",
  plugin_hot_reload: "Загрузка плагинов",
  telegram_outbound_poller: "Отправка в Telegram",
  gesture_controller: "Режим жестов",
  gpu_worker: "Воркер нейросетей",
};

const STATE_LABELS: Record<ServiceState, string> = {
  running: "работает",
  stopped: "остановлена",
  degraded: "работает с ошибкой",
  failed: "сбой",
};

function isBroken(service: ServiceHealth): boolean {
  return service.state === "failed" || service.state === "degraded";
}

function reportFilename(now: Date): string {
  const pad = (value: number): string => String(value).padStart(2, "0");
  const date = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`;
  return `nabve-report-${date}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}.zip`;
}

function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), RELEASE_URL_DELAY_MS);
}

export function DiagnosticsPanel(): JSX.Element {
  const [overview, setOverview] = useState<DiagnosticsOverview | null>(null);
  const [loadError, setLoadError] = useState("");
  const [includeContent, setIncludeContent] = useState(false);
  const [building, setBuilding] = useState(false);
  const [reportError, setReportError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh(): Promise<void> {
    try {
      setOverview(await getDiagnostics());
      setLoadError("");
    } catch (err) {
      console.error("Failed to load diagnostics:", err);
      setLoadError("Не удалось узнать состояние служб.");
    }
  }

  usePolling(refresh, POLL_INTERVAL_MS);

  async function handleCreateReport(): Promise<void> {
    setBuilding(true);
    setReportError("");
    setNotice("");
    try {
      const filename = reportFilename(new Date());
      saveBlob(await createDiagnosticsReport(includeContent), filename);
      setNotice(`Отчёт собран: ${filename}`);
    } catch (err) {
      console.error("Failed to build the diagnostics report:", err);
      setReportError(err instanceof Error ? err.message : "Не удалось собрать отчёт.");
    } finally {
      setBuilding(false);
    }
  }

  return (
    <div className="settings-panel__profile">
      <div className="settings-panel__field">
        <span className="settings-panel__label">Отчёт для разработчика</span>
        <p className="status-detail">
          Архив с журналом работы, версиями и настройками. Он сохраняется на этот компьютер и никуда не отправляется сам.
          Ключи, токены, почта, телефоны и путь к домашней папке вырезаются.
        </p>
        <label className="settings-panel__radio">
          <input
            type="checkbox"
            checked={includeContent}
            disabled={building}
            onChange={(event) => setIncludeContent(event.target.checked)}
          />
          Включить мои фразы и тексты сообщений
        </label>
        <p className={includeContent ? "diagnostics__warning" : "status-detail"}>
          {includeContent
            ? "В отчёт попадёт всё, что вы говорили ассистенту, и параметры команд."
            : "Фразы будут скрыты, но отдельные слова латиницей могут остаться. Проверьте архив перед отправкой."}
        </p>
        <div className="row">
          <button type="button" disabled={building} onClick={() => void handleCreateReport()}>
            {building ? "Собираю…" : "Собрать отчёт"}
          </button>
        </div>
        {reportError && <p className="status-error">{reportError}</p>}
        {notice && <p className="settings-panel__success">{notice}</p>}
      </div>

      <div className="settings-panel__field">
        <span className="settings-panel__label">Службы{overview ? ` · версия ${overview.app_version}` : ""}</span>
        {loadError && <p className="status-error">{loadError}</p>}
        {!overview && !loadError && <p className="status-detail">Загрузка…</p>}
        {overview && (
          <ul className="diagnostics__services">
            {overview.services.map((service) => (
              <li key={service.name} className={`diagnostics__service diagnostics__service--${service.state}`}>
                <span>{SERVICE_LABELS[service.name] ?? service.name}</span>
                <span className="diagnostics__state">{STATE_LABELS[service.state]}</span>
                {isBroken(service) && service.error && <span className="diagnostics__error">{service.error}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
