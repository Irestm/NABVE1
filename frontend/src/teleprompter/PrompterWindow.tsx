import { useCallback, useEffect, useRef, useState } from "react";
import { getScript } from "../api/teleprompter";
import type { Script } from "../api/teleprompter";
import { t, useInterfaceLanguage } from "../i18n";
import { Prompter } from "./Prompter";
import { PrompterStage } from "./PrompterStage";
import type { StageSize } from "./PrompterStage";
import { prompterDesktop } from "./desktop";
import type { PrompterMessage } from "./desktop";
import type { Status } from "./engine";
import { usePrompterSettings } from "./usePrompterSettings";
import "./PrompterWindow.css";

const HEARTBEAT_MS = 500;

type FrameMessage = Extract<PrompterMessage, { type: "frame" }>;

export interface PrompterWindowParams {
  scriptId: number;
  copy: boolean;
  mirror: boolean;
}

export function readPrompterParams(search: string): PrompterWindowParams | null {
  const params = new URLSearchParams(search);
  const scriptId = Number(params.get("script"));
  if (params.get("view") !== "teleprompter" || !Number.isInteger(scriptId) || scriptId <= 0) {
    return null;
  }
  return { scriptId, copy: params.get("role") === "copy", mirror: params.get("mirror") === "1" };
}

function useScript(scriptId: number): { script: Script | null; error: string } {
  const [script, setScript] = useState<Script | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getScript(scriptId)
      .then(setScript)
      .catch((failure: unknown) => {
        console.error("Failed to load the teleprompter script:", failure);
        setError(failure instanceof Error ? failure.message : String(failure));
      });
    return prompterDesktop()?.onMessage((message) => {
      if (message.type === "script" && message.script.id === scriptId) {
        setScript(message.script);
      }
    });
  }, [scriptId]);
  return { script, error };
}

function WindowError({ message }: { message: string }): JSX.Element {
  return (
    <div className="tp-window__error" role="alert">
      <p>{message}</p>
      <button type="button" onClick={() => prompterDesktop()?.close()}>
        {t("Закрыть")}
      </button>
    </div>
  );
}

function MainPrompter({ scriptId }: { scriptId: number }): JSX.Element | null {
  const { script, error } = useScript(scriptId);
  const { settings, error: settingsError, update, flush } = usePrompterSettings();
  const lastFrame = useRef<FrameMessage | null>(null);
  const commands = useRef<{ toggle: () => void; restart: () => void } | null>(null);

  const close = useCallback((): void => {
    void flush().finally(() => prompterDesktop()?.close());
  }, [flush]);

  const onFrame = useCallback((offset: number, status: Status, size: StageSize): void => {
    lastFrame.current = { type: "frame", scriptId, offset, status, size };
    prompterDesktop()?.send(lastFrame.current);
  }, [scriptId]);

  useEffect(() => {
    const unsubscribe = prompterDesktop()?.onMessage((message) => {
      if (message.type !== "command") {
        return;
      }
      if (message.command === "close") {
        close();
      } else {
        commands.current?.[message.command]();
      }
    });
    const heartbeat = setInterval(() => {
      if (lastFrame.current) {
        prompterDesktop()?.send(lastFrame.current);
      }
    }, HEARTBEAT_MS);
    return () => {
      unsubscribe?.();
      clearInterval(heartbeat);
    };
  }, [close]);

  const registerCommands = useCallback((next: { toggle: () => void; restart: () => void }): void => {
    commands.current = next;
  }, []);
  const toggleFullscreen = useCallback((): void => prompterDesktop()?.toggleFullscreen(), []);
  const resizeWindow = useCallback((size: StageSize): void => prompterDesktop()?.resize(size), []);

  if (!script || !settings) {
    const message = error || settingsError;
    return message ? <WindowError message={message} /> : null;
  }
  return (
    <Prompter
      html={script.content}
      settings={settings}
      onSettings={update}
      onClose={close}
      onToggleFullscreen={toggleFullscreen}
      onFrame={onFrame}
      onResizeWindow={resizeWindow}
      registerCommands={registerCommands}
    />
  );
}

function CopyPrompter({ scriptId, mirror }: { scriptId: number; mirror: boolean }): JSX.Element | null {
  const { script } = useScript(scriptId);
  const { settings } = usePrompterSettings();
  const [frame, setFrame] = useState<FrameMessage | null>(null);

  useEffect(
    () =>
      prompterDesktop()?.onMessage((message) => {
        if (message.type === "frame") {
          setFrame(message);
        }
      }),
    [],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        prompterDesktop()?.send({ type: "command", command: "close" });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (!script || !settings || !frame) {
    return null;
  }
  const scale = Math.min(window.innerWidth / frame.size.width, window.innerHeight / frame.size.height);
  return (
    <div className="tp-window__copy" style={{ background: settings.background_color }}>
      <div style={{ width: frame.size.width, height: frame.size.height, transform: `scale(${scale})`, flexShrink: 0 }}>
        <PrompterStage
          html={script.content}
          settings={{ ...settings, mirror_horizontal: mirror, background_opacity: 100 }}
          size={frame.size}
          countdown={frame.status.countdown}
          offset={frame.offset}
        />
      </div>
    </div>
  );
}

export function PrompterWindow({ scriptId, copy, mirror }: PrompterWindowParams): JSX.Element {
  useInterfaceLanguage();
  useEffect(() => {
    document.documentElement.classList.add("tp-window");
    return () => document.documentElement.classList.remove("tp-window");
  }, []);
  return copy ? <CopyPrompter scriptId={scriptId} mirror={mirror} /> : <MainPrompter scriptId={scriptId} />;
}
