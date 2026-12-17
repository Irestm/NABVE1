import { useState } from "react";
import { getAIBridgeStatus, runCommand } from "../api/client";
import type { AIBridgeStatus, ProviderName } from "../types";
import { ProviderCard } from "./ProviderCard";
import { usePolling } from "../hooks/usePolling";
import "./StatusPanel.css";
import { t } from "../i18n";

const STATUS_POLL_INTERVAL_MS = 5000;

const ALL_PROVIDERS: ProviderName[] = ["gemini", "chatgpt", "deepseek", "grok"];

export function StatusPanel(): JSX.Element {
  const [status, setStatus] = useState<AIBridgeStatus | null>(null);
  const [revealing, setRevealing] = useState(false);
  const [busyProvider, setBusyProvider] = useState<ProviderName | null>(null);
  const [error, setError] = useState("");

  async function poll(): Promise<void> {
    try {
      setStatus(await getAIBridgeStatus());
    } catch {
    }
  }

  usePolling(poll, STATUS_POLL_INTERVAL_MS);

  async function handleReveal(): Promise<void> {
    setRevealing(true);
    setError("");
    try {
      await runCommand("ai_bridge_show_provider");
    } catch (err) {
      console.error("Failed to reveal the active AI provider's window:", err);
      setError(t("Не удалось показать окно провайдера."));
    } finally {
      setRevealing(false);
    }
  }

  async function handleLogin(provider: ProviderName): Promise<void> {
    setBusyProvider(provider);
    setError("");
    try {
      await runCommand("ai_bridge_provider_login", { provider });
    } catch (err) {
      console.error(`Failed to open the login window for ${provider}:`, err);
      setError(t("Не удалось открыть окно входа."));
    } finally {
      setBusyProvider(null);
    }
  }

  async function handleLogout(provider: ProviderName): Promise<void> {
    setBusyProvider(provider);
    setError("");
    try {
      await runCommand("ai_bridge_provider_logout", { provider });
      setStatus((prev) => (prev ? { ...prev, logged_in: { ...prev.logged_in, [provider]: false } } : prev));
    } catch (err) {
      console.error(`Failed to log out of ${provider}:`, err);
      setError(t("Не удалось выйти из провайдера."));
    } finally {
      setBusyProvider(null);
    }
  }

  async function handleImportSession(provider: ProviderName): Promise<void> {
    setBusyProvider(provider);
    setError("");
    try {
      const response = await runCommand("ai_bridge_provider_import_session", { provider });
      if (response.status === "failed") {
        setError(response.message || t("Не удалось импортировать сессию."));
        return;
      }
      setStatus((prev) => (prev ? { ...prev, logged_in: { ...prev.logged_in, [provider]: true } } : prev));
    } catch (err) {
      console.error(`Failed to import a browser session for ${provider}:`, err);
      setError(t("Не удалось импортировать сессию."));
    } finally {
      setBusyProvider(null);
    }
  }

  return (
    <div className="status-panel">
      <div className="status-panel__row status-panel__row--header">
        <span className="status-panel__label">{t("ИИ-провайдер")}</span>
        <button
          className="status-panel__reveal"
          onClick={() => void handleReveal()}
          disabled={revealing}
          title={t("Показать вкладку провайдера")}
        >
          {revealing ? "…" : t("показать")}
        </button>
      </div>

      {error && <p className="status-error">{error}</p>}

      <div className="status-panel__provider-grid">
        {(status?.order ?? ALL_PROVIDERS).map((name) => (
          <ProviderCard
            key={name}
            provider={name}
            active={status?.active_provider === name}
            limited={Boolean(status?.limit_reached?.[name])}
            loggedIn={Boolean(status?.logged_in?.[name])}
            busy={busyProvider === name}
            onLogin={() => void handleLogin(name)}
            onLogout={() => void handleLogout(name)}
            onImportSession={() => void handleImportSession(name)}
          />
        ))}
      </div>
    </div>
  );
}
