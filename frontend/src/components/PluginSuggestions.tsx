import { useEffect, useState } from "react";
import {
  approvePluginSuggestion,
  getPluginSuggestionCode,
  listPluginSuggestions,
  rejectPluginSuggestion,
} from "../api/client";
import { isPageActive } from "../hooks/usePageActive";
import type { PluginSuggestion } from "../types";
import { serverText, t } from "../i18n";

const POLL_INTERVAL_MS = 15000;

export function PluginSuggestions(): JSX.Element | null {
  const [suggestions, setSuggestions] = useState<PluginSuggestion[]>([]);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [codeById, setCodeById] = useState<Record<number, string>>({});
  const [viewedIds, setViewedIds] = useState<Set<number>>(new Set());
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    let hasSucceededOnce = false;
    let startupAttempt = 0;
    const STARTUP_MAX_ATTEMPTS = 5;
    const STARTUP_RETRY_DELAY_MS = 1000;

    async function poll(): Promise<void> {
      try {
        const result = await listPluginSuggestions();
        if (!cancelled) {
          setSuggestions(result);
          setError("");
          hasSucceededOnce = true;
        }
      } catch (error) {
        if (cancelled) {
          return;
        }
        if (!hasSucceededOnce && startupAttempt < STARTUP_MAX_ATTEMPTS) {
          startupAttempt += 1;
          setTimeout(() => void poll(), STARTUP_RETRY_DELAY_MS);
          return;
        }
        console.error("Failed to poll plugin suggestions:", error);
        setError(t("Не удалось получить предложения плагинов"));
      }
    }

    void poll();
    const interval = window.setInterval(() => {
      if (isPageActive()) {
        void poll();
      }
    }, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, []);

  async function handleShowCode(suggestion: PluginSuggestion): Promise<void> {
    if (expandedId === suggestion.id) {
      setExpandedId(null);
      return;
    }
    setViewedIds((prev) => new Set(prev).add(suggestion.id));
    if (!codeById[suggestion.id]) {
      try {
        const code = await getPluginSuggestionCode(suggestion.id);
        setCodeById((prev) => ({ ...prev, [suggestion.id]: code }));
      } catch (error) {
        console.error("Failed to load plugin suggestion code:", error);
        setError(t("Не удалось загрузить код плагина"));
        return;
      }
    }
    setExpandedId(suggestion.id);
  }

  async function handleApprove(suggestion: PluginSuggestion): Promise<void> {
    setBusyId(suggestion.id);
    try {
      await approvePluginSuggestion(suggestion.id);
      setSuggestions((prev) => prev.filter((item) => item.id !== suggestion.id));
    } catch (error) {
      console.error("Failed to approve a plugin suggestion:", error);
      setError(t("Не удалось включить плагин"));
    } finally {
      setBusyId(null);
    }
  }

  async function handleReject(suggestion: PluginSuggestion): Promise<void> {
    setBusyId(suggestion.id);
    try {
      await rejectPluginSuggestion(suggestion.id);
      setSuggestions((prev) => prev.filter((item) => item.id !== suggestion.id));
    } catch (error) {
      console.error("Failed to reject a plugin suggestion:", error);
      setError(t("Не удалось отклонить плагин"));
    } finally {
      setBusyId(null);
    }
  }

  if (suggestions.length === 0 && !error) {
    return null;
  }

  return (
    <div className="plugin-suggestions">
      <h3>{t("Предложенные плагины")}</h3>
      {error && <p className="status-error">{error}</p>}
      {suggestions.map((suggestion) => {
        const canQuickApprove = !suggestion.requires_manual_review || viewedIds.has(suggestion.id);
        const isBusy = busyId === suggestion.id;
        return (
          <div key={suggestion.id} className="plugin-suggestion-card">
            <p className="plugin-suggestion-message">{serverText(suggestion.message)}</p>

            {suggestion.requires_manual_review && (
              <div className="plugin-suggestion-warning">
                {t("Требует ручного просмотра кода перед включением")}
                <ul>
                  {suggestion.safety_flags.map((flag) => (
                    <li key={flag}>{flag}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="row">
              <button onClick={() => void handleShowCode(suggestion)}>
                {expandedId === suggestion.id ? t("Скрыть код") : t("Показать код")}
              </button>
              <button
                disabled={!canQuickApprove || isBusy}
                title={
                  canQuickApprove
                    ? undefined
                    : t("Сначала откройте код, чтобы включить этот плагин")
                }
                onClick={() => void handleApprove(suggestion)}
              >
                {t("Включить")}
              </button>
              <button className="danger" disabled={isBusy} onClick={() => void handleReject(suggestion)}>
                {t("Отклонить")}
              </button>
            </div>

            {expandedId === suggestion.id && (
              <pre className="plugin-suggestion-code">{codeById[suggestion.id] ?? t("Загрузка...")}</pre>
            )}
          </div>
        );
      })}
    </div>
  );
}
