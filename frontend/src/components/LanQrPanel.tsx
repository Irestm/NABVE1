import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { getLanUrl } from "../api/client";
import { getLanAccess, setLanAccess, type LanAccessState } from "../api/network";
import { isElectron } from "../platform/electronAdapter";
import { t } from "../i18n";

const MAX_ATTEMPTS = 5;
const RETRY_DELAY_MS = 1000;

export function LanQrPanel(): JSX.Element | null {
  const [access, setAccess] = useState<LanAccessState | null>(null);
  const [url, setUrl] = useState<string>("");
  const [qrDataUrl, setQrDataUrl] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [busy, setBusy] = useState<boolean>(false);

  useEffect(() => {
    if (!isElectron()) {
      return;
    }
    let cancelled = false;
    let attempt = 0;

    async function load(): Promise<void> {
      attempt += 1;
      try {
        const state = await getLanAccess();
        if (cancelled) {
          return;
        }
        setAccess(state);
        if (!state.active) {
          return;
        }
        const { url: lanUrl } = await getLanUrl();
        if (cancelled) {
          return;
        }
        setUrl(lanUrl);
        const dataUrl = await QRCode.toDataURL(lanUrl, { margin: 1, width: 160 });
        if (!cancelled) {
          setQrDataUrl(dataUrl);
        }
      } catch (loadError) {
        if (cancelled) {
          return;
        }
        if (attempt < MAX_ATTEMPTS) {
          setTimeout(() => void load(), RETRY_DELAY_MS);
          return;
        }
        console.error("Failed to build the LAN QR code:", loadError);
        setError(t("Не удалось определить адрес в локальной сети."));
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleToggle(enabled: boolean): Promise<void> {
    setBusy(true);
    setError("");
    try {
      setAccess(await setLanAccess(enabled));
    } catch (toggleError) {
      console.error("Failed to change LAN access:", toggleError);
      setError(t("Не удалось изменить доступ из локальной сети."));
    } finally {
      setBusy(false);
    }
  }

  if (!isElectron()) {
    return null;
  }

  return (
    <div className="lan-qr-panel">
      {access && (
        <label className="lan-toggle">
          <input
            type="checkbox"
            checked={access.enabled}
            disabled={busy || access.env_override}
            onChange={(event) => void handleToggle(event.target.checked)}
          />
          {t("Доступ с телефона по локальной сети")}
        </label>
      )}
      {access && !access.active && !access.restart_required && (
        <p className="lan-url">{t("Ассистент доступен только на этом компьютере.")}</p>
      )}
      {access?.enabled && (
        <p className="lan-url">{t("Включайте только в доверенной сети: соединение не шифруется.")}</p>
      )}
      {access?.restart_required && (
        <p className="status-warning">{t("Перезапустите приложение, чтобы изменение вступило в силу.")}</p>
      )}
      {access?.env_override && <p className="lan-url">{t("Адрес задан переменной ASSISTANT_BIND_HOST.")}</p>}
      {error && <p className="status-error">{error}</p>}
      {access?.active && qrDataUrl && <img src={qrDataUrl} alt={t("QR-код для {url}", { url })} width={160} height={160} />}
      {access?.active && url && <p className="lan-url">{url}</p>}
    </div>
  );
}
