import { Settings as SettingsIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { createPortal } from "react-dom";
import { getProfileFact, runCommand, saveAboutMe, setProfileFact } from "../api/client";
import { COLOR_SCHEME_OPTIONS } from "../design/colorScheme";
import type { ColorSchemePreference } from "../design/colorScheme";
import { DESIGNS } from "../design/registry";
import { BackupsPanel } from "./BackupsPanel";
import { CustomCommandsPanel } from "./CustomCommandsPanel";
import { DiagnosticsPanel } from "./DiagnosticsPanel";
import { PersonalityPanel } from "./PersonalityPanel";
import { PowerSettingsPanel } from "./PowerSettingsPanel";
import { VoiceSettingsPanel } from "./VoiceSettingsPanel";
import type { DesignId } from "../design/types";
import "./SettingsPanel.css";
import { INTERFACE_LANGUAGES, setInterfaceLanguage, t, useInterfaceLanguage } from "../i18n";
import type { InterfaceLanguage } from "../i18n";

const ASSISTANT_NAME_KEY = "assistant_name";
const ABOUT_ME_KEY = "about_me";
const GENDER_KEY = "gender";
const STOP_WORD_KEY = "stop_word";
type Gender = "male" | "female";
const DEFAULT_GENDER: Gender = "male";
const CLAUDE_LOGIN_POLL_MS = 3000;
const CLAUDE_LOGIN_POLL_MAX_ATTEMPTS = 40;

type SettingsTab = "design" | "profile" | "voice" | "personality" | "power" | "code" | "diagnostics";

interface ClaudeAuthStatus {
  loggedIn: boolean;
  email: string | undefined;
  error: string | undefined;
}

interface SettingsPanelProps {
  designId: DesignId;
  onDesignChange: (id: DesignId) => void;
  colorScheme?: ColorSchemePreference;
  onColorSchemeChange?: (preference: ColorSchemePreference) => void;
}

export function SettingsPanel({
  designId,
  onDesignChange,
  colorScheme,
  onColorSchemeChange,
}: SettingsPanelProps): JSX.Element {
  const language = useInterfaceLanguage();
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<SettingsTab>("design");
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");

  const [nameInput, setNameInput] = useState("");
  const [savedName, setSavedName] = useState("");
  const [nameStatus, setNameStatus] = useState("");

  const [aboutInput, setAboutInput] = useState("");
  const [savedAbout, setSavedAbout] = useState("");
  const [aboutStatus, setAboutStatus] = useState("");
  const [savingAbout, setSavingAbout] = useState(false);

  const [gender, setGender] = useState<Gender>(DEFAULT_GENDER);
  const [savingGender, setSavingGender] = useState(false);

  const [stopWordInput, setStopWordInput] = useState("");
  const [savedStopWord, setSavedStopWord] = useState("");
  const [stopWordStatus, setStopWordStatus] = useState("");

  const [claudeStatus, setClaudeStatus] = useState<ClaudeAuthStatus | null>(null);
  const [claudeChecking, setClaudeChecking] = useState(false);
  const [claudeLoggingIn, setClaudeLoggingIn] = useState(false);
  const claudePollTimeout = useRef<number | null>(null);

  useEffect(() => {
    if (!open || loaded) {
      return;
    }
    let cancelled = false;

    async function load(): Promise<void> {
      try {
        const [name, about, genderFact, stopWord] = await Promise.all([
          getProfileFact(ASSISTANT_NAME_KEY),
          getProfileFact(ABOUT_ME_KEY),
          getProfileFact(GENDER_KEY),
          getProfileFact(STOP_WORD_KEY),
        ]);
        if (cancelled) {
          return;
        }
        setNameInput(name ?? "");
        setSavedName(name ?? "");
        setAboutInput(about ?? "");
        setSavedAbout(about ?? "");
        setGender(genderFact === "female" ? "female" : DEFAULT_GENDER);
        setStopWordInput(stopWord ?? "");
        setSavedStopWord(stopWord ?? "");
        setLoaded(true);
      } catch (error) {
        if (!cancelled) {
          console.error("Failed to load profile settings:", error);
          setError(t("Не удалось загрузить настройки профиля."));
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [open, loaded]);

  async function checkClaudeStatus(): Promise<ClaudeAuthStatus> {
    const response = await runCommand("claude_cli_status");
    const result = (response.result ?? {}) as Partial<ClaudeAuthStatus>;
    const status: ClaudeAuthStatus = {
      loggedIn: Boolean(result.loggedIn),
      email: typeof result.email === "string" ? result.email : undefined,
      error: typeof result.error === "string" ? result.error : undefined,
    };
    setClaudeStatus(status);
    return status;
  }

  useEffect(() => {
    if (!open || tab !== "code" || claudeStatus !== null) {
      return;
    }
    setClaudeChecking(true);
    checkClaudeStatus()
      .catch((error) => {
        console.error("Failed to check Claude Code CLI status:", error);
        setClaudeStatus({ loggedIn: false, email: undefined, error: t("Не удалось проверить статус.") });
      })
      .finally(() => setClaudeChecking(false));
  }, [open, tab, claudeStatus]);

  useEffect(() => {
    return () => {
      if (claudePollTimeout.current !== null) {
        window.clearTimeout(claudePollTimeout.current);
      }
    };
  }, []);

  function pollClaudeStatusUntilLoggedIn(attempt = 0): void {
    if (attempt >= CLAUDE_LOGIN_POLL_MAX_ATTEMPTS) {
      setClaudeLoggingIn(false);
      return;
    }
    claudePollTimeout.current = window.setTimeout(() => {
      checkClaudeStatus()
        .then((status) => {
          if (status.loggedIn) {
            setClaudeLoggingIn(false);
          } else {
            pollClaudeStatusUntilLoggedIn(attempt + 1);
          }
        })
        .catch(() => pollClaudeStatusUntilLoggedIn(attempt + 1));
    }, CLAUDE_LOGIN_POLL_MS);
  }

  async function handleClaudeLogin(): Promise<void> {
    setClaudeLoggingIn(true);
    try {
      await runCommand("claude_cli_login");
      pollClaudeStatusUntilLoggedIn();
    } catch (error) {
      console.error("Failed to start Claude Code CLI login:", error);
      setClaudeLoggingIn(false);
    }
  }

  async function handleSaveName(): Promise<void> {
    const trimmed = nameInput.trim();
    if (!trimmed) {
      return;
    }
    setNameStatus("");
    try {
      await setProfileFact(ASSISTANT_NAME_KEY, trimmed);
      setSavedName(trimmed);
      setNameStatus(t("Сохранено."));
    } catch (error) {
      console.error("Failed to save the assistant name:", error);
      setNameStatus(t("Не удалось сохранить имя."));
    }
  }

  async function handleSaveStopWord(): Promise<void> {
    const normalized = stopWordInput.trim().toLowerCase();
    if (!normalized) {
      return;
    }
    setStopWordStatus("");
    try {
      await setProfileFact(STOP_WORD_KEY, normalized);
      setSavedStopWord(normalized);
      setStopWordInput(normalized);
      setStopWordStatus(t("Сохранено."));
    } catch (error) {
      console.error("Failed to save the stop word:", error);
      setStopWordStatus(t("Не удалось сохранить стоп-слово."));
    }
  }

  async function handleSaveAbout(): Promise<void> {
    const trimmed = aboutInput.trim();
    if (!trimmed) {
      return;
    }
    setSavingAbout(true);
    setAboutStatus("");
    try {
      const extractedKeys = await saveAboutMe(trimmed);
      setSavedAbout(trimmed);
      setAboutStatus(
        extractedKeys.length > 0
          ? t("Запомнил (выделил {length} факт(а/ов): {extractedKeys}).", { length: extractedKeys.length, extractedKeys: extractedKeys.join(", ") })
          : t("Запомнил дословно."),
      );
    } catch (error) {
      console.error("Failed to save the about-me text:", error);
      setAboutStatus(t("Не удалось сохранить."));
    } finally {
      setSavingAbout(false);
    }
  }

  async function handleGenderChange(next: Gender): Promise<void> {
    setSavingGender(true);
    setError("");
    try {
      await setProfileFact(GENDER_KEY, next);
      setGender(next);
    } catch (error) {
      console.error("Failed to save the gender setting:", error);
      setError(t("Не удалось сохранить обращение."));
    } finally {
      setSavingGender(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className="sidebar__item settings-gear"
        style={{ "--item-accent": "var(--glow-listening)" } as CSSProperties}
        onClick={() => setOpen(true)}
      >
        <span className="sidebar__item-icon" aria-hidden="true">
          <SettingsIcon size={20} />
        </span>
        <span className="sidebar__item-label">{t("Настройки ассистента")}</span>
      </button>

      {open &&
        createPortal(
          <div className="settings-overlay" role="dialog" aria-modal="true" aria-label={t("Настройки")}>
            <div className="settings-overlay__backdrop" onClick={() => setOpen(false)} />
          <div className="settings-panel">
            <div className="settings-panel__header">
              <h2>{t("Настройки")}</h2>
              <button
                type="button"
                className="settings-panel__close"
                onClick={() => setOpen(false)}
                aria-label={t("Закрыть настройки")}
              >
                ×
              </button>
            </div>

            <div className="settings-panel__tabs">
              <button
                type="button"
                className={`settings-panel__tab${tab === "design" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("design")}
              >
                {t("Дизайн")}
              </button>
              <button
                type="button"
                className={`settings-panel__tab${tab === "profile" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("profile")}
              >
                {t("Профиль")}
              </button>
              <button
                type="button"
                className={`settings-panel__tab${tab === "voice" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("voice")}
              >
                {t("Голос")}
              </button>
              <button
                type="button"
                className={`settings-panel__tab${tab === "personality" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("personality")}
              >
                {t("Личность")}
              </button>
              <button
                type="button"
                className={`settings-panel__tab${tab === "power" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("power")}
              >
                {t("Питание")}
              </button>
              <button
                type="button"
                className={`settings-panel__tab${tab === "code" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("code")}
              >
                {t("Генерация кода")}
              </button>
              <button
                type="button"
                className={`settings-panel__tab${tab === "diagnostics" ? " settings-panel__tab--active" : ""}`}
                onClick={() => setTab("diagnostics")}
              >
                {t("Диагностика")}
              </button>
            </div>

            {error && <p className="status-error">{error}</p>}

            {tab === "design" ? (
              <div className="settings-panel__design">
                {colorScheme && onColorSchemeChange && (
                  <div className="settings-panel__field">
                    <span className="settings-panel__label">{t("Тема интерфейса")}</span>
                    <div className="segmented" role="radiogroup" aria-label={t("Тема интерфейса")}>
                      {COLOR_SCHEME_OPTIONS.map((option) => (
                        <button
                          key={option.id}
                          type="button"
                          role="radio"
                          aria-checked={colorScheme === option.id}
                          className={`segmented__option${colorScheme === option.id ? " segmented__option--active" : ""}`}
                          onClick={() => onColorSchemeChange(option.id)}
                        >
                          {t(option.label)}
                        </button>
                      ))}
                    </div>
                    {DESIGNS.find((design) => design.id === designId)?.colorScheme && (
                      <span className="settings-panel__hint">{t("У этого дизайна всегда дневная тема.")}</span>
                    )}
                  </div>
                )}
                <div className="settings-panel__design-grid">
                  {DESIGNS.map((design) => {
                    const Component = design.Component;
                    const active = design.id === designId;
                    return (
                      <div
                        key={design.id}
                        role="button"
                        tabIndex={0}
                        className={`design-card${active ? " design-card--active" : ""}`}
                        onClick={() => onDesignChange(design.id)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault();
                            onDesignChange(design.id);
                          }
                        }}
                        title={t(design.description)}
                      >
                        <span className="design-card__preview" aria-hidden="true">
                          <Component state="idle" />
                        </span>
                        <span className="design-card__name">{t(design.name)}</span>
                        <span className="design-card__tagline">{t(design.tagline)}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : tab === "profile" ? (
              <div className="settings-panel__profile">
                {!loaded && !error && <p className="status-detail">{t("Загрузка…")}</p>}

                <label className="settings-panel__field">
                  <span className="settings-panel__label">{t("Язык интерфейса")}</span>
                  <select
                    value={language}
                    onChange={(event) => setInterfaceLanguage(event.target.value as InterfaceLanguage)}
                  >
                    {INTERFACE_LANGUAGES.map(({ code, label }) => (
                      <option key={code} value={code}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>

                <div className="settings-panel__field">
                  <span className="settings-panel__label">{t("Имя ассистента")}</span>
                  <div className="row">
                    <input
                      type="text"
                      value={nameInput}
                      onChange={(event) => setNameInput(event.target.value)}
                      placeholder={t("Как называть себя")}
                    />
                    <button
                      type="button"
                      onClick={() => void handleSaveName()}
                      disabled={!nameInput.trim() || nameInput.trim() === savedName}
                    >
                      {t("Сохранить")}
                    </button>
                  </div>
                  {nameStatus && <p className="status-detail">{nameStatus}</p>}
                </div>

                <div className="settings-panel__field">
                  <span className="settings-panel__label">{t("О себе")}</span>
                  <textarea
                    className="settings-panel__about-input"
                    value={aboutInput}
                    onChange={(event) => setAboutInput(event.target.value)}
                    placeholder={t("Расскажи о себе — ассистент запомнит это")}
                    rows={5}
                  />
                  <div className="row">
                    <button
                      type="button"
                      onClick={() => void handleSaveAbout()}
                      disabled={savingAbout || !aboutInput.trim() || aboutInput.trim() === savedAbout}
                    >
                      {savingAbout ? t("Запоминаю…") : t("Запомнить")}
                    </button>
                  </div>
                  {aboutStatus && <p className="status-detail">{aboutStatus}</p>}
                </div>

                <div className="settings-panel__field">
                  <span className="settings-panel__label">{t("Обращение")}</span>
                  <div className="row">
                    <label className="settings-panel__radio">
                      <input
                        type="radio"
                        name="gender"
                        checked={gender === "male"}
                        disabled={savingGender}
                        onChange={() => void handleGenderChange("male")}
                      />
                      {t("Сэр (мужской)")}
                    </label>
                    <label className="settings-panel__radio">
                      <input
                        type="radio"
                        name="gender"
                        checked={gender === "female"}
                        disabled={savingGender}
                        onChange={() => void handleGenderChange("female")}
                      />
                      {t("Мэм (женский)")}
                    </label>
                  </div>
                </div>

                <div className="settings-panel__field">
                  <span className="settings-panel__label">{t("Стоп-слово")}</span>
                  <p className="status-detail">
                    {t("Скажите его в любой момент, чтобы ассистент перестал реагировать на что-либо, и повторите то же слово ещё раз, чтобы он снова начал вас слушать.")}
                  </p>
                  <div className="row">
                    <input
                      type="text"
                      value={stopWordInput}
                      onChange={(event) => setStopWordInput(event.target.value)}
                      placeholder={t("Например: стоп")}
                    />
                    <button
                      type="button"
                      onClick={() => void handleSaveStopWord()}
                      disabled={!stopWordInput.trim() || stopWordInput.trim() === savedStopWord}
                    >
                      {t("Сохранить")}
                    </button>
                  </div>
                  {stopWordStatus && <p className="status-detail">{stopWordStatus}</p>}
                </div>

                <CustomCommandsPanel />
              </div>
            ) : tab === "voice" ? (
              <VoiceSettingsPanel />
            ) : tab === "personality" ? (
              <PersonalityPanel />
            ) : tab === "power" ? (
              <PowerSettingsPanel />
            ) : tab === "diagnostics" ? (
              <>
                <DiagnosticsPanel />
                <BackupsPanel />
              </>
            ) : tab === "code" ? (
              <div className="settings-panel__profile">
                <div className="settings-panel__field">
                  <span className="settings-panel__label">{t("Подключение Claude для генерации кода")}</span>
                  <p className="status-detail">
                    {t("Единая точка правды для генерации кода в проекте (плагины, PHP-фиксы и т.д.) — Claude Code CLI. Если он уже авторизован на этой машине (например, из сессии PyCharm), отдельный вход не нужен.")}
                  </p>
                  {claudeChecking && !claudeStatus && <p className="status-detail">{t("Проверяю статус…")}</p>}
                  {claudeStatus && (
                    <p className={claudeStatus.loggedIn ? "settings-panel__success" : "status-error"}>
                      {claudeStatus.loggedIn
                        ? t("Claude подключён{value}", { value: claudeStatus.email ? ` (${claudeStatus.email})` : "" })
                        : t("Claude не подключён — генерация кода недоступна{value}", { value: claudeStatus.error ? ` (${claudeStatus.error})` : "" })}
                    </p>
                  )}
                  {claudeStatus && !claudeStatus.loggedIn && (
                    <div className="row">
                      <button type="button" onClick={() => void handleClaudeLogin()} disabled={claudeLoggingIn}>
                        {claudeLoggingIn ? t("Ожидаю вход в браузере…") : t("Войти в Claude")}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ) : null}
          </div>
          </div>,
          document.body,
        )}
    </>
  );
}
