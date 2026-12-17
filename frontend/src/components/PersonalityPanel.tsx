import { useEffect, useState } from "react";
import { getProfileFact, listCommunicationStyles, setProfileFact } from "../api/client";
import type { CommunicationStyle } from "../types";
import "./PersonalityPanel.css";
import { serverText, t } from "../i18n";

const COMMUNICATION_STYLE_KEY = "communication_style";
const BREATH_EFFECT_KEY = "breath_effect_enabled";
const DELAY_EFFECT_ENABLED_KEY = "delay_effect_enabled";
const DELAY_SECONDS_KEY = "delay_seconds";
const VOICE_FX_MODE_KEY = "voice_fx_mode";
const CONFIRMATION_PHRASE_ENABLED_KEY = "confirmation_phrase_enabled";
const DEFAULT_DELAY_SECONDS = "0.3";
type VoiceFxMode = "none" | "tunnel" | "robotic";
const DEFAULT_STYLE_KEY = "polite";
const MAX_SELECTED_STYLES = 3;

function describeIntonation(rate: number): string {
  if (rate > 1.02) {
    return t("быстрее и выше");
  }
  if (rate < 0.98) {
    return t("медленнее и ниже");
  }
  return t("обычный темп");
}

function parseStyleKeys(raw: string | null): string[] {
  if (!raw) {
    return [DEFAULT_STYLE_KEY];
  }
  const keys = raw
    .split(",")
    .map((key) => key.trim())
    .filter(Boolean);
  return keys.length > 0 ? keys : [DEFAULT_STYLE_KEY];
}

export function PersonalityPanel(): JSX.Element {
  const [styles, setStyles] = useState<CommunicationStyle[]>([]);
  const [selectedStyles, setSelectedStyles] = useState<string[]>([DEFAULT_STYLE_KEY]);
  const [savingStyles, setSavingStyles] = useState(false);

  const [breathEffect, setBreathEffect] = useState(false);
  const [savingBreathEffect, setSavingBreathEffect] = useState(false);

  const [delayEffect, setDelayEffect] = useState(false);
  const [delaySeconds, setDelaySeconds] = useState(DEFAULT_DELAY_SECONDS);
  const [savingDelayEffect, setSavingDelayEffect] = useState(false);

  const [voiceFxMode, setVoiceFxMode] = useState<VoiceFxMode>("none");
  const [savingVoiceFxMode, setSavingVoiceFxMode] = useState(false);

  const [confirmationPhrase, setConfirmationPhrase] = useState(false);
  const [savingConfirmationPhrase, setSavingConfirmationPhrase] = useState(false);

  const [error, setError] = useState<string>("");
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let attempt = 0;
    const MAX_ATTEMPTS = 5;
    const RETRY_DELAY_MS = 1000;

    async function load(): Promise<void> {
      attempt += 1;
      try {
        const [availableStyles, style, breath, delayOn, delaySecondsFact, fxMode, confirmPhrase] =
          await Promise.all([
            listCommunicationStyles(),
            getProfileFact(COMMUNICATION_STYLE_KEY),
            getProfileFact(BREATH_EFFECT_KEY),
            getProfileFact(DELAY_EFFECT_ENABLED_KEY),
            getProfileFact(DELAY_SECONDS_KEY),
            getProfileFact(VOICE_FX_MODE_KEY),
            getProfileFact(CONFIRMATION_PHRASE_ENABLED_KEY),
          ]);
        if (cancelled) {
          return;
        }
        setStyles(availableStyles);
        setSelectedStyles(parseStyleKeys(style));
        setBreathEffect(breath === "1");
        setDelayEffect(delayOn === "1");
        setDelaySeconds(delaySecondsFact ?? DEFAULT_DELAY_SECONDS);
        setVoiceFxMode(fxMode === "tunnel" || fxMode === "robotic" ? fxMode : "none");
        setConfirmationPhrase(confirmPhrase === "1");
        setLoaded(true);
      } catch (error) {
        if (cancelled) {
          return;
        }
        if (attempt < MAX_ATTEMPTS) {
          setTimeout(() => void load(), RETRY_DELAY_MS);
          return;
        }
        console.error("Failed to load personality settings:", error);
        setError(t("Не удалось загрузить настройки личности."));
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleToggleStyle(key: string): Promise<void> {
    const isSelected = selectedStyles.includes(key);
    if (!isSelected && selectedStyles.length >= MAX_SELECTED_STYLES) {
      return;
    }
    const next = isSelected ? selectedStyles.filter((selected) => selected !== key) : [...selectedStyles, key];
    const toSave = next.length > 0 ? next : [DEFAULT_STYLE_KEY];

    setSavingStyles(true);
    setError("");
    try {
      await setProfileFact(COMMUNICATION_STYLE_KEY, toSave.join(","));
      setSelectedStyles(toSave);
    } catch (error) {
      console.error("Failed to save the communication style:", error);
      setError(t("Не удалось сохранить стиль общения."));
    } finally {
      setSavingStyles(false);
    }
  }

  async function handleToggleBreathEffect(): Promise<void> {
    const next = !breathEffect;
    setSavingBreathEffect(true);
    setError("");
    try {
      await setProfileFact(BREATH_EFFECT_KEY, next ? "1" : "0");
      setBreathEffect(next);
    } catch (error) {
      console.error("Failed to save the breath-effect setting:", error);
      setError(t("Не удалось сохранить настройку звука."));
    } finally {
      setSavingBreathEffect(false);
    }
  }

  async function handleToggleDelayEffect(): Promise<void> {
    const next = !delayEffect;
    setSavingDelayEffect(true);
    setError("");
    try {
      await setProfileFact(DELAY_EFFECT_ENABLED_KEY, next ? "1" : "0");
      setDelayEffect(next);
    } catch (error) {
      console.error("Failed to save the delay-effect setting:", error);
      setError(t("Не удалось сохранить настройку задержки."));
    } finally {
      setSavingDelayEffect(false);
    }
  }

  async function handleSaveDelaySeconds(): Promise<void> {
    const clamped = Math.min(3.0, Math.max(0.3, Number(delaySeconds) || 0.3));
    const value = clamped.toFixed(1);
    setDelaySeconds(value);
    try {
      await setProfileFact(DELAY_SECONDS_KEY, value);
    } catch (error) {
      console.error("Failed to save the delay duration:", error);
      setError(t("Не удалось сохранить длительность задержки."));
    }
  }

  async function handleToggleConfirmationPhrase(): Promise<void> {
    const next = !confirmationPhrase;
    setSavingConfirmationPhrase(true);
    setError("");
    try {
      await setProfileFact(CONFIRMATION_PHRASE_ENABLED_KEY, next ? "1" : "0");
      setConfirmationPhrase(next);
    } catch (error) {
      console.error("Failed to save the confirmation-phrase setting:", error);
      setError(t("Не удалось сохранить настройку подтверждения."));
    } finally {
      setSavingConfirmationPhrase(false);
    }
  }

  async function handleVoiceFxModeChange(mode: VoiceFxMode): Promise<void> {
    setSavingVoiceFxMode(true);
    setError("");
    try {
      await setProfileFact(VOICE_FX_MODE_KEY, mode);
      setVoiceFxMode(mode);
    } catch (error) {
      console.error("Failed to save the voice-fx setting:", error);
      setError(t("Не удалось сохранить голосовой эффект."));
    } finally {
      setSavingVoiceFxMode(false);
    }
  }

  return (
    <div className="personality-panel">
      {error && <p className="status-error">{error}</p>}
      {!loaded && !error && <p className="status-detail">{t("Загрузка…")}</p>}

      <div className="personality-panel__field">
        <span className="personality-panel__label">
          {t("Стиль общения — можно смешать до ")}{MAX_SELECTED_STYLES}{t(" черт (")}{selectedStyles.length}/{MAX_SELECTED_STYLES})
        </span>
        <div className="personality-panel__styles">
          {styles.map((style) => {
            const isActive = selectedStyles.includes(style.key);
            const atCap = !isActive && selectedStyles.length >= MAX_SELECTED_STYLES;
            return (
              <button
                key={style.key}
                type="button"
                className={`personality-panel__style${isActive ? " personality-panel__style--active" : ""}`}
                onClick={() => void handleToggleStyle(style.key)}
                disabled={savingStyles || atCap}
                title={t("Интонация: {describeIntonation}", { describeIntonation: describeIntonation(style.prosody_rate) })}
              >
                {serverText(style.label)}
              </button>
            );
          })}
        </div>
      </div>

      <div className="personality-panel__field">
        <span className="personality-panel__label">{t("Звуковые эффекты")}</span>
        <label className="personality-panel__checkbox">
          <input
            type="checkbox"
            checked={breathEffect}
            disabled={savingBreathEffect}
            onChange={() => void handleToggleBreathEffect()}
          />
          {t("Звук вдоха перед ответом")}
        </label>

        <label className="personality-panel__checkbox">
          <input
            type="checkbox"
            checked={delayEffect}
            disabled={savingDelayEffect}
            onChange={() => void handleToggleDelayEffect()}
          />
          {t("Затяжка в ответе")}
        </label>

        <label className="personality-panel__checkbox">
          <input
            type="checkbox"
            checked={confirmationPhrase}
            disabled={savingConfirmationPhrase}
            onChange={() => void handleToggleConfirmationPhrase()}
          />
          {t("Подтверждение перед выполнением (Да, сэр / Да, мэм)")}
        </label>
        <p className="status-detail">{t("Фраза зависит от пола, указанного в профиле")}</p>
        {delayEffect && (
          <div className="row personality-panel__delay-row">
            <input
              type="number"
              min={0.3}
              max={3.0}
              step={0.1}
              value={delaySeconds}
              onChange={(event) => setDelaySeconds(event.target.value)}
              onBlur={() => void handleSaveDelaySeconds()}
            />
            <span className="personality-panel__unit">{t("сек")}</span>
          </div>
        )}

        <div className="personality-panel__radio-group">
          <label className="personality-panel__radio">
            <input
              type="radio"
              name="voice-fx-mode"
              checked={voiceFxMode === "none"}
              disabled={savingVoiceFxMode}
              onChange={() => void handleVoiceFxModeChange("none")}
            />
            {t("Без эффекта")}
          </label>
          <label className="personality-panel__radio">
            <input
              type="radio"
              name="voice-fx-mode"
              checked={voiceFxMode === "tunnel"}
              disabled={savingVoiceFxMode}
              onChange={() => void handleVoiceFxModeChange("tunnel")}
            />
            {t("Голос как в тоннеле")}
          </label>
          <label className="personality-panel__radio">
            <input
              type="radio"
              name="voice-fx-mode"
              checked={voiceFxMode === "robotic"}
              disabled={savingVoiceFxMode}
              onChange={() => void handleVoiceFxModeChange("robotic")}
            />
            {t("Роботизированный голос")}
          </label>
        </div>
      </div>
    </div>
  );
}
