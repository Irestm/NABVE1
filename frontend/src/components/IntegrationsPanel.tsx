import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import {
  deleteGithubPat,
  deleteYoutubeApiKey,
  disconnectSpotify,
  getBlenderAddonDownloadUrl,
  getFigmaPluginDownloadUrl,
  getGithubPatStatus,
  getSpotifyStatus,
  getWordpressPluginDownloadUrl,
  getYoutubeStatus,
  saveGithubPat,
  saveSpotifyClientId,
  saveYoutubeApiKey,
  startSpotifyLogin,
} from "../api/client";
import { ApiKeyField } from "./ApiKeyField";
import { IntegrationTile } from "./IntegrationTile";
import { StatusPanel } from "./StatusPanel";
import { TelegramIntegrationPanel } from "./TelegramIntegrationPanel";
import type { GithubStatus, SpotifyStatus, YouTubeStatus } from "../types";
import { INTEGRATIONS, featureTitle, keyOf, toPin } from "../quickPanel/catalog";
import { reveal, usePinTarget } from "../quickPanel/context";
import { Pinnable } from "../quickPanel/PinButton";
import "./IntegrationTile.css";
import "./IntegrationsPanel.css";
import { phrase, t } from "../i18n";
import type { Phrase } from "../i18n";

const OFFICE_GUIDE_STEPS = [
  phrase("Нужен уже установленный LibreOffice (Linux) или Microsoft Office (Windows) — NABVE использует его напрямую, свой редактор не ставит и ничего скачивать не нужно."),
  phrase("Word: скажите или напишите «Открой Word» либо «Создай документ»."),
  phrase("Excel: «Открой Excel» либо «Создай таблицу»."),
  phrase("PowerPoint: «Открой презентацию» либо «Создай PowerPoint»."),
  phrase("Access: «Открой базу данных <имя>»."),
  phrase("OneNote: «Открой блокнот <имя>»."),
  phrase("Дальше — голосом или текстом прямо в открытом документе: «напиши текст…», «вставь строку», «перейди на слайд 3» и т.д."),
];

const SPOTIFY_LOGIN_POLL_MS = 3000;
const SPOTIFY_LOGIN_POLL_MAX_ATTEMPTS = 40;

const YOUTUBE_API_KEY_GUIDE_STEPS = [
  phrase("Откройте console.cloud.google.com и создайте проект (или выберите существующий)."),
  phrase("В разделе «APIs & Services» → «Library» найдите «YouTube Data API v3» и нажмите «Enable»."),
  phrase("В «APIs & Services» → «Credentials» нажмите «Create Credentials» → «API key»."),
  phrase("Скопируйте полученный ключ и вставьте его в поле ниже."),
];

const SPOTIFY_SETUP_GUIDE_STEPS = [
  phrase("Откройте developer.spotify.com/dashboard и войдите со своим аккаунтом Spotify."),
  phrase("Нажмите «Create app», укажите любое имя/описание."),
  phrase("В Redirect URIs добавьте адрес ниже (скопируйте его целиком) и сохраните."),
  phrase("Скопируйте Client ID со страницы приложения и вставьте его в поле ниже — Client Secret не нужен."),
];

const GITHUB_PAT_GUIDE_STEPS = [
  phrase("Откройте github.com/settings/tokens и нажмите «Generate new token» (classic хватит)."),
  phrase("Для приватных репозиториев отметьте scope «repo»; для только публичных можно вообще без токена."),
  phrase("Скопируйте токен (виден только один раз) и вставьте его в поле ниже."),
];

const TELEGRAM_GUIDE_STEPS = [
  phrase("Получите свои api_id/api_hash на my.telegram.org/apps — бесплатно, один раз на всё приложение."),
  phrase("Введите их в форму выше и нажмите «Сохранить»."),
  phrase("Нажмите «+ Добавить аккаунт», укажите метку и номер телефона в международном формате."),
  phrase("Введите код, который придёт в само приложение Telegram."),
  phrase("Если включена двухфакторная аутентификация — введите облачный пароль на последнем шаге."),
];

const AI_SESSIONS_GUIDE_STEPS = [
  phrase("Ниже — список браузерных ИИ-провайдеров (Gemini/ChatGPT/DeepSeek/Grok)."),
  phrase("Нажмите «Войти» у нужного провайдера — откроется окно браузера с обычной страницей входа."),
  phrase("Войдите в свой аккаунт как обычно и закройте окно — статус обновится на «подключено»."),
  phrase("Цепочка участвует в ответах, только если включена на странице «Провайдеры ИИ»."),
];

interface DownloadableIntegration {
  id: string;
  tagline: Phrase;
  downloadUrl: string;
  downloadFilename: string;
  afterDownloadSteps: Phrase[];
  manualSteps: Phrase[];
}

const DOWNLOADABLE: Record<string, DownloadableIntegration> = {
  wordpress: {
    id: "wordpress",
    tagline: phrase("Загружаете docx/PDF/картинку в админке — NABVE готовит из неё черновик поста"),
    downloadUrl: getWordpressPluginDownloadUrl(),
    downloadFilename: "nabve-wordpress-plugin.zip",
    afterDownloadSteps: [
      phrase("В админке сайта: Плагины → Добавить новый → Загрузить плагин → выберите скачанный файл → Установить → Активировать."),
      phrase("В меню слева появится пункт «NABVE» — адрес и токен там уже подставлены, ничего вводить не нужно."),
      phrase("Дальше можно загружать файлы — NABVE сам сделает черновик поста. Публикует его только человек, из обычного редактора WordPress."),
    ],
    manualSteps: [
      phrase("Скопируйте папку wordpress-plugin в wp-content/plugins/ вашего сайта на WordPress."),
      phrase("В админке: Плагины → найдите «NABVE Bridge» → Активировать."),
      phrase("В меню слева откройте «NABVE» и укажите вручную: адрес backend NABVE (например http://<IP этого компьютера в локальной сети>:8756) и API-токен из файла data/api_token.txt в папке проекта."),
    ],
  },
  figma: {
    id: "figma",
    tagline: phrase("Голосовые команды рисуют/двигают/красят слои прямо в открытом документе"),
    downloadUrl: getFigmaPluginDownloadUrl(),
    downloadFilename: "nabve-figma-plugin.zip",
    afterDownloadSteps: [
      phrase("Распакуйте скачанный архив в любую папку."),
      phrase("В Figma Desktop: Plugins → Development → Import plugin from manifest… → выберите manifest.json из распакованной папки."),
      phrase("Раз за сессию запускайте: Plugins → Development → NABVE Voice Control — токен уже вписан, дальше плагин работает в фоне, пока открыта Figma."),
    ],
    manualSteps: [
      phrase("В папке figma_plugin выполните: npm install, затем npm run build."),
      phrase("Откройте ui.html в текстовом редакторе и впишите в WS_TOKEN значение из файла data/api_token.txt."),
      phrase("В Figma Desktop: Plugins → Development → Import plugin from manifest… → выберите manifest.json из этой же папки."),
    ],
  },
  blender: {
    id: "blender",
    tagline: phrase("Голосом — объекты, модификаторы, материалы, рендер"),
    downloadUrl: getBlenderAddonDownloadUrl(),
    downloadFilename: "nabve-blender-addon.zip",
    afterDownloadSteps: [
      phrase("В Blender: Edit → Preferences → Add-ons → Install… → выберите скачанный .zip."),
      phrase("Включите галочку у аддона «NABVE Voice Control» в списке."),
      phrase("Больше ничего настраивать не нужно — свой локальный сервер аддон поднимает сам и начинает слушать команды сразу после включения."),
    ],
    manualSteps: [
      phrase("В Blender: Edit → Preferences → Add-ons → Install… → укажите папку blender_addon (или сначала заархивируйте её в .zip сами)."),
      phrase("Включите галочку у аддона «NABVE Voice Control» в списке."),
    ],
  },
};

function InstructionToggle({ steps }: { steps: Phrase[] }): JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="api-key-field__toggle" onClick={() => setOpen((v) => !v)}>
        {open ? t("Скрыть инструкцию") : t("Инструкция")}
      </button>
      {open && (
        <ol className="api-key-field__steps">
          {steps.map((step, index) => (
            <li key={index}>{t(step)}</li>
          ))}
        </ol>
      )}
    </>
  );
}

function DownloadableDetail({ integration }: { integration: DownloadableIntegration }): JSX.Element {
  const [afterOpen, setAfterOpen] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  return (
    <>
      <p className="status-detail">{t(integration.tagline)}</p>
      <div className="row">
        <a className="integration-detail__download" href={integration.downloadUrl} download={integration.downloadFilename}>
          {t("Скачать")}
        </a>
      </div>
      <button type="button" className="api-key-field__toggle" onClick={() => setAfterOpen((v) => !v)}>
        {afterOpen ? t("Скрыть инструкцию") : t("Инструкция")}
      </button>
      {afterOpen && (
        <ol className="api-key-field__steps">
          {integration.afterDownloadSteps.map((step, index) => (
            <li key={index}>{t(step)}</li>
          ))}
        </ol>
      )}
      <button
        type="button"
        className="api-key-field__toggle api-key-field__toggle--secondary"
        onClick={() => setManualOpen((v) => !v)}
      >
        {manualOpen ? t("Скрыть") : t("Кнопка не сработала — установить вручную")}
      </button>
      {manualOpen && (
        <ol className="api-key-field__steps">
          {integration.manualSteps.map((step, index) => (
            <li key={index}>{t(step)}</li>
          ))}
        </ol>
      )}
    </>
  );
}

export function IntegrationsPanel(): JSX.Element {
  const [openId, setOpenId] = useState<string | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  const [youtubeStatus, setYoutubeStatus] = useState<YouTubeStatus | null>(null);
  const [youtubeError, setYoutubeError] = useState("");


  const [spotifyStatus, setSpotifyStatus] = useState<SpotifyStatus | null>(null);
  const [spotifyError, setSpotifyError] = useState("");
  const [spotifyClientIdInput, setSpotifyClientIdInput] = useState("");
  const [spotifyLoggingIn, setSpotifyLoggingIn] = useState(false);
  const [spotifySetupOpen, setSpotifySetupOpen] = useState(false);
  const spotifyPollTimeout = useRef<number | null>(null);

  const [githubStatus, setGithubStatus] = useState<GithubStatus | null>(null);
  const [githubError, setGithubError] = useState("");

  useEffect(() => {
    getYoutubeStatus()
      .then(setYoutubeStatus)
      .catch((error) => {
        console.error("Failed to load YouTube integration status:", error);
        setYoutubeError(t("Не удалось загрузить статус интеграции с YouTube."));
      });
  }, []);

  useEffect(() => {
    getSpotifyStatus()
      .then(setSpotifyStatus)
      .catch((error) => {
        console.error("Failed to load Spotify status:", error);
        setSpotifyError(t("Не удалось загрузить статус Spotify."));
      });
  }, []);

  useEffect(() => {
    getGithubPatStatus()
      .then(setGithubStatus)
      .catch((error) => {
        console.error("Failed to load GitHub status:", error);
        setGithubError(t("Не удалось загрузить статус GitHub."));
      });
  }, []);

  useEffect(() => {
    return () => {
      if (spotifyPollTimeout.current !== null) {
        window.clearTimeout(spotifyPollTimeout.current);
      }
    };
  }, []);

  function pollSpotifyStatusUntilConnected(attempt = 0): void {
    if (attempt >= SPOTIFY_LOGIN_POLL_MAX_ATTEMPTS) {
      setSpotifyLoggingIn(false);
      return;
    }
    spotifyPollTimeout.current = window.setTimeout(() => {
      getSpotifyStatus()
        .then((status) => {
          setSpotifyStatus(status);
          if (status.connected) {
            setSpotifyLoggingIn(false);
          } else {
            pollSpotifyStatusUntilConnected(attempt + 1);
          }
        })
        .catch(() => pollSpotifyStatusUntilConnected(attempt + 1));
    }, SPOTIFY_LOGIN_POLL_MS);
  }

  async function handleSpotifyLogin(): Promise<void> {
    setSpotifyLoggingIn(true);
    setSpotifyError("");
    try {
      const authorizeUrl = await startSpotifyLogin();
      window.open(authorizeUrl, "_blank", "noopener,noreferrer");
      pollSpotifyStatusUntilConnected();
    } catch (error) {
      console.error("Failed to start Spotify login:", error);
      setSpotifyError(t("Не удалось начать вход в Spotify."));
      setSpotifyLoggingIn(false);
    }
  }

  async function handleSaveSpotifyClientId(): Promise<void> {
    const trimmed = spotifyClientIdInput.trim();
    if (!trimmed) {
      return;
    }
    setSpotifyError("");
    try {
      setSpotifyStatus(await saveSpotifyClientId(trimmed));
      setSpotifyClientIdInput("");
    } catch (error) {
      console.error("Failed to save the Spotify Client ID:", error);
      setSpotifyError(t("Не удалось сохранить Client ID."));
    }
  }

  async function handleSpotifyDisconnect(): Promise<void> {
    setSpotifyError("");
    try {
      setSpotifyStatus(await disconnectSpotify());
    } catch (error) {
      console.error("Failed to disconnect Spotify:", error);
      setSpotifyError(t("Не удалось отключить Spotify."));
    }
  }

  usePinTarget("integration:", setOpenId);

  useEffect(() => {
    if (openId !== null) {
      reveal(() => detailRef.current);
    }
  }, [openId]);

  function toggle(id: string): void {
    setOpenId((current) => (current === id ? null : id));
  }

  const openTile = INTEGRATIONS.find((tile) => keyOf(tile.id) === openId) ?? null;

  return (
    <div className="section integrations-panel">
      <h3>{t("Интеграции")}</h3>
      <p className="status-detail">{t("Нажмите на плитку, чтобы подключить или настроить.")}</p>

      <div className="integration-tile-grid">
        {INTEGRATIONS.map((tile) => {
          const name = featureTitle(tile);
          return (
            <Pinnable key={tile.id} pin={toPin(tile)} title={name}>
              <IntegrationTile
                name={name}
                icon={<tile.Icon size={20} />}
                brandColor={tile.color}
                active={openId === keyOf(tile.id)}
                onClick={() => toggle(keyOf(tile.id))}
              />
            </Pinnable>
          );
        })}
      </div>

      <div
        ref={detailRef}
        className={`integration-detail${openTile ? " integration-detail--open" : ""}`}
        style={openTile ? ({ "--brand-color": openTile.color } as CSSProperties) : undefined}
      >
        <div className="integration-detail__inner">
          {openTile && (
            <>
              <p className="integration-detail__title">
                <openTile.Icon size={20} />
                {featureTitle(openTile)}
              </p>

              {openId !== null && openId in DOWNLOADABLE && <DownloadableDetail integration={DOWNLOADABLE[openId]} />}

              {openId === "youtube" && (
                <>
                  <p className="status-detail">
                    {t("Поиск и управление видео: через браузер — работает из коробки, ничего не нужно вводить. Свой ключ — необязательный апгрейд: бесплатно, но не безлимитно (~100 поисков в день).")}
                  </p>
                  {youtubeError && <p className="status-error">{youtubeError}</p>}
                  {youtubeStatus && (
                    <ApiKeyField
                      label={t("Свой YouTube API-ключ")}
                      configured={youtubeStatus.key_configured}
                      configuredText={t("Ключ активен — использовано {units_used} из {daily_limit} units сегодня.", { units_used: youtubeStatus.units_used, daily_limit: youtubeStatus.daily_limit })}
                      notConfiguredText={t("Ключ не задан — используется браузер.")}
                      guideTitle={t("Как получить бесплатный ключ")}
                      guideSteps={YOUTUBE_API_KEY_GUIDE_STEPS}
                      onSave={async (apiKey) => setYoutubeStatus(await saveYoutubeApiKey(apiKey))}
                      onDelete={async () => setYoutubeStatus(await deleteYoutubeApiKey())}
                    />
                  )}
                </>
              )}

              {openId === "spotify" && (
                <>
                  <p className="status-detail">
                    {t("Официальный API Spotify + вход через браузер. Нужен бесплатный Client ID из своего приложения в Spotify — Client Secret не требуется.")}
                  </p>
                  {spotifyError && <p className="status-error">{spotifyError}</p>}
                  {spotifyStatus && (
                    <>
                      <p className={spotifyStatus.connected ? "api-key-field__success" : "status-detail"}>
                        {spotifyStatus.connected
                          ? t("Spotify подключён.")
                          : spotifyStatus.client_id_configured
                            ? t("Client ID задан — осталось войти.")
                            : t("Не настроено.")}
                      </p>
                      {!spotifyStatus.client_id_configured && (
                        <div className="row">
                          <input
                            type="text"
                            value={spotifyClientIdInput}
                            onChange={(event) => setSpotifyClientIdInput(event.target.value)}
                            placeholder="Spotify Client ID"
                          />
                          <button
                            type="button"
                            onClick={() => void handleSaveSpotifyClientId()}
                            disabled={!spotifyClientIdInput.trim()}
                          >
                            {t("Сохранить")}
                          </button>
                        </div>
                      )}
                      {spotifyStatus.client_id_configured && !spotifyStatus.connected && (
                        <div className="row">
                          <button type="button" onClick={() => void handleSpotifyLogin()} disabled={spotifyLoggingIn}>
                            {spotifyLoggingIn ? t("Ожидаю вход в браузере…") : t("Войти в Spotify")}
                          </button>
                        </div>
                      )}
                      {spotifyStatus.client_id_configured && (
                        <div className="row">
                          <button type="button" onClick={() => void handleSpotifyDisconnect()}>
                            {spotifyStatus.connected ? t("Отключить") : t("Сбросить Client ID")}
                          </button>
                        </div>
                      )}
                      <button
                        type="button"
                        className="api-key-field__toggle"
                        onClick={() => setSpotifySetupOpen((open) => !open)}
                      >
                        {spotifySetupOpen ? t("Скрыть инструкцию") : t("Как получить Client ID")}
                      </button>
                      {spotifySetupOpen && (
                        <ol className="api-key-field__steps">
                          <li>{t(SPOTIFY_SETUP_GUIDE_STEPS[0])}</li>
                          <li>{t(SPOTIFY_SETUP_GUIDE_STEPS[1])}</li>
                          <li>
                            {t(SPOTIFY_SETUP_GUIDE_STEPS[2])}
                            <br />
                            <code>{spotifyStatus.redirect_uri}</code>
                          </li>
                          <li>{t(SPOTIFY_SETUP_GUIDE_STEPS[3])}</li>
                        </ol>
                      )}
                    </>
                  )}
                </>
              )}

              {openId === "github" && (
                <>
                  {githubError && <p className="status-error">{githubError}</p>}
                  {githubStatus && (
                    <ApiKeyField
                      label="GitHub Personal Access Token"
                      configured={githubStatus.pat_configured}
                      helperText={t("Нужен только для анализа файлов из приватных репозиториев — публичные и так доступны без токена.")}
                      configuredText={t("Токен активен.")}
                      notConfiguredText={t("Токен не задан — публичные репозитории всё равно доступны.")}
                      guideTitle={t("Как получить токен")}
                      guideSteps={GITHUB_PAT_GUIDE_STEPS}
                      onSave={async (pat) => setGithubStatus(await saveGithubPat(pat))}
                      onDelete={async () => setGithubStatus(await deleteGithubPat())}
                    />
                  )}
                </>
              )}

              {openId === "telegram" && (
                <>
                  <TelegramIntegrationPanel />
                  <InstructionToggle steps={TELEGRAM_GUIDE_STEPS} />
                </>
              )}

              {openId === "ai_sessions" && (
                <>
                  <p className="status-detail">
                    {t("Экспериментальная браузерная цепочка (Gemini/ChatGPT/DeepSeek/Grok). По умолчанию выключена — включается на странице «Провайдеры ИИ». Здесь можно войти в аккаунт или импортировать уже открытую сессию браузера.")}
                  </p>
                  <p className="status-error">
                    {t("На свой риск: автоматизация веб-интерфейсов может нарушать условия использования этих сервисов.")}
                  </p>
                  <StatusPanel />
                  <InstructionToggle steps={AI_SESSIONS_GUIDE_STEPS} />
                </>
              )}

              {openId === "office" && (
                <>
                  <p className="status-detail">
                    {t("Word, Excel, PowerPoint, Access, OneNote — голосом или текстом, без API-ключей и без скачивания: NABVE управляет уже установленным на этом компьютере офисным пакетом напрямую.")}
                  </p>
                  <InstructionToggle steps={OFFICE_GUIDE_STEPS} />
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
