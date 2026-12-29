import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { createPortal } from "react-dom";
import { Download, FileUp, Play, Plus, Trash2 } from "lucide-react";
import { importDocument } from "../api/teleprompter";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { useTask } from "../hooks/useTask";
import { PinButton } from "../quickPanel/PinButton";
import { usePinTarget, useSyncPins } from "../quickPanel/context";
import { t } from "../i18n";
import { Prompter } from "./Prompter";
import { PrompterPreview } from "./PrompterPreview";
import { ScriptEditor } from "./ScriptEditor";
import { SettingsPane } from "./SettingsPane";
import type { ScreenChoice } from "./SettingsPane";
import { prompterDesktop } from "./desktop";
import type { PrompterDisplay } from "./desktop";
import { fontPixels, formatTime, pixelsPerSecond } from "./engine";
import { countWords, escapeHtml, markdownToHtml, plainTextToHtml, sanitizeHtml } from "./richText";
import { usePrompterSettings } from "./usePrompterSettings";
import { useScripts } from "./useScripts";
import "./TeleprompterPage.css";

const TEXT_FILE = /\.(txt|md|markdown|html?)$/i;
const ACCEPTED_FILES = ".txt,.md,.markdown,.html,.htm,.docx,.odt";
const MAX_FILE_TITLE = 200;

async function readText(file: File): Promise<string> {
  const bytes = await file.arrayBuffer();
  const [first, second] = new Uint8Array(bytes);
  if (first === 0xff && second === 0xfe) {
    return new TextDecoder("utf-16le").decode(bytes);
  }
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1251").decode(bytes);
  }
}

async function readFile(file: File): Promise<{ title: string; content: string }> {
  const title = file.name.replace(/\.[^.]+$/, "").slice(0, MAX_FILE_TITLE) || t("Без названия");
  if (!TEXT_FILE.test(file.name)) {
    const imported = await importDocument(file);
    return { title, content: sanitizeHtml(imported.content, { keepColors: false }) };
  }
  const text = await readText(file);
  if (/\.html?$/i.test(file.name)) {
    return { title, content: sanitizeHtml(text) };
  }
  return { title, content: /\.txt$/i.test(file.name) ? plainTextToHtml(text) : markdownToHtml(text) };
}

function downloadHtml(title: string, content: string): void {
  const page = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${escapeHtml(title)}</title></head><body>${sanitizeHtml(content)}</body></html>`;
  const url = URL.createObjectURL(new Blob([page], { type: "text/html" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${title.replace(/[\\/:*?"<>|]/g, "_")}.html`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function leaveFullscreen(): void {
  if (document.fullscreenElement) {
    document.exitFullscreen().catch((failure: unknown) => console.error("Failed to leave full screen:", failure));
  }
}

function enterFullscreen(): void {
  document.documentElement
    .requestFullscreen?.()
    .catch((failure: unknown) => console.error("Failed to enter full screen:", failure));
}

export function TeleprompterPage(): JSX.Element {
  const desktop = prompterDesktop();
  const { busy, error, run } = useTask();
  const reportSaveError = useCallback(
    (failure: unknown): void =>
      void run(async () => {
        throw failure;
      }),
    [run],
  );
  const { scripts, current, unsaved, load, open, create, remove, edit, save } = useScripts(reportSaveError);
  const { settings, error: settingsError, update, flush, reload } = usePrompterSettings();
  const [displays, setDisplays] = useState<PrompterDisplay[]>([]);
  const [screens, setScreens] = useState<ScreenChoice>({ displayId: null, copies: [] });
  const [liveId, setLiveId] = useState<number | null>(null);
  const followedId = useRef<number | null>(null);
  const live = liveId !== null;
  const [overlay, setOverlay] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [layout, setLayout] = useState({ height: 0, width: 1 });
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    void run(load);
  }, [load, run]);

  useEffect(() => {
    if (!desktop) {
      return undefined;
    }
    const refresh = (): void => {
      desktop
        .displays()
        .then(setDisplays)
        .catch((failure: unknown) => console.error("Failed to list the displays:", failure));
    };
    refresh();
    window.addEventListener("focus", refresh);
    const unsubscribe = desktop.onMessage((message) => {
      if (message.type === "frame") {
        setLiveId(message.scriptId);
      } else if (message.type === "closed") {
        setLiveId(null);
        void reload();
      }
    });
    return () => {
      window.removeEventListener("focus", refresh);
      unsubscribe();
    };
  }, [desktop, reload]);

  useEffect(() => {
    if (liveId === null) {
      followedId.current = null;
      return;
    }
    if (scripts === null || busy || followedId.current === liveId) {
      return;
    }
    followedId.current = liveId;
    if (current?.id !== liveId) {
      void run(() => open(liveId));
    }
  }, [busy, current, liveId, open, run, scripts]);

  usePinTarget("script:", (key) => void run(() => open(Number(key))), scripts !== null && !busy && !live);
  useSyncPins("script", scripts);

  const html = current?.content ?? "";
  const words = useMemo(() => countWords(html), [html]);
  const onContentHeight = useCallback(
    (height: number, width: number): void => setLayout({ height, width }),
    [],
  );

  const summary = useMemo((): string => {
    const count = t("Слов: {count}", { count: words });
    if (!settings || words === 0) {
      return count;
    }
    const pace = pixelsPerSecond(settings, layout.width);
    const distance = layout.height - fontPixels(settings, layout.width) * settings.line_height;
    if (pace === 0 || distance <= 0) {
      return count;
    }
    const seconds = Math.ceil(distance / pace);
    const speed = Math.round((words / (layout.height / pace)) * 60);
    return `${count} · ${t("около {time}, {speed} слов в минуту", { time: formatTime(seconds), speed })}`;
  }, [layout, settings, words]);

  function start(): void {
    if (!current || !settings) {
      return;
    }
    if (!desktop && settings.fullscreen) {
      enterFullscreen();
    }
    void run(async () => {
      await Promise.all([save(), flush()]);
      if (!desktop) {
        setOverlay(true);
        return;
      }
      const opened = await desktop.open({
        scriptId: current.id,
        displayId: screens.displayId,
        fullscreen: settings.fullscreen,
        alwaysOnTop: settings.always_on_top,
        copies: screens.copies,
      });
      setLiveId(opened ? current.id : null);
    });
  }

  const closeOverlay = useCallback((): void => {
    setOverlay(false);
    leaveFullscreen();
  }, []);
  const toggleFullscreen = useCallback(
    (): void => (document.fullscreenElement ? leaveFullscreen() : enterFullscreen()),
    [],
  );

  function onFile(event: ChangeEvent<HTMLInputElement>): void {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      void run(async () => {
        const { title, content } = await readFile(file);
        await create(title, content);
      });
    }
  }

  const importButton = (
    <button type="button" className="button--secondary" disabled={busy} onClick={() => fileInput.current?.click()}>
      <FileUp size={17} />
      {t("Открыть файл")}
    </button>
  );
  const createButton = (
    <button
      type="button"
      className="button--secondary"
      disabled={busy}
      onClick={() => void run(() => create(t("Новый текст"), ""))}
    >
      <Plus size={17} />
      {t("Новый текст")}
    </button>
  );
  const message = error || settingsError;

  return (
    <div className="tp-page">
      <input ref={fileInput} type="file" accept={ACCEPTED_FILES} hidden onChange={onFile} />
      {message && (
        <p className="tp-error" role="alert">
          {message}
        </p>
      )}

      {scripts === null && !message && <p className="tp-note">{t("Загрузка…")}</p>}
      {scripts?.length === 0 && (
        <section className="tp-empty">
          <h2>{t("Суфлёр")}</h2>
          <p>{t("Добавьте текст, и он будет плавно прокручиваться на экране, пока вы читаете.")}</p>
          <div className="tp-actions">
            {createButton}
            {importButton}
          </div>
        </section>
      )}

      {current && settings && (
        <>
          <div className="tp-bar">
            <select
              className="tp-bar__select"
              value={current.id}
              disabled={busy || live}
              aria-label={t("Выбрать текст")}
              onChange={(event) => void run(() => open(Number(event.target.value)))}
            >
              {scripts?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.id === current.id ? current.title : item.title}
                </option>
              ))}
            </select>
            {createButton}
            {importButton}
            <button
              type="button"
              className="tp-start"
              disabled={busy || live || words === 0}
              onClick={start}
            >
              <Play size={18} />
              {t("Начать показ")}
            </button>
          </div>

          <div className="tp-columns">
            <section className="tp-main">
              <div className="tp-title">
                <input
                  value={current.title}
                  maxLength={200}
                  aria-label={t("Название")}
                  onChange={(event) => edit({ title: event.target.value })}
                />
                <PinButton
                  pin={{ id: `script:${current.id}`, title: current.title || t("Без названия"), icon: null }}
                  title={current.title}
                />
                <button
                  type="button"
                  className="tp-tool"
                  title={t("Скачать")}
                  aria-label={t("Скачать")}
                  onClick={() => downloadHtml(current.title, current.content)}
                >
                  <Download size={18} />
                </button>
                <button
                  type="button"
                  className="tp-tool"
                  title={t("Удалить текст")}
                  aria-label={t("Удалить текст")}
                  disabled={live}
                  onClick={() => setDeleting(true)}
                >
                  <Trash2 size={18} />
                </button>
              </div>
              <ScriptEditor scriptId={current.id} content={current.content} onChange={(content) => edit({ content })} />
              <p className="tp-note">
                {summary} · {unsaved ? t("Сохраняю…") : t("Сохранено")}
              </p>
            </section>
            <aside className="tp-side">
              <PrompterPreview html={html} settings={settings} live={live} onContentHeight={onContentHeight} />
              <SettingsPane
                settings={settings}
                onChange={update}
                displays={displays}
                screens={screens}
                onScreens={setScreens}
                desktop={desktop !== undefined}
              />
            </aside>
          </div>
        </>
      )}

      {deleting && current && (
        <ConfirmDialog
          title={t("Удалить текст")}
          message={t("Текст «{title}» удалится насовсем.", { title: current.title })}
          confirmLabel={t("Удалить")}
          busy={busy}
          onCancel={() => setDeleting(false)}
          onConfirm={() =>
            void run(async () => {
              await remove();
              setDeleting(false);
            })
          }
        />
      )}
      {overlay &&
        settings &&
        createPortal(
          <Prompter
            html={html}
            settings={settings}
            onSettings={update}
            onClose={closeOverlay}
            onToggleFullscreen={toggleFullscreen}
          />,
          document.body,
        )}
    </div>
  );
}
