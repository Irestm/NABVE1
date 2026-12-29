import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import type { PrompterSettings } from "../api/teleprompter";
import { t } from "../i18n";
import { prompterDesktop } from "./desktop";
import type { PrompterMessage, RemoteCommand } from "./desktop";
import { formatTime } from "./engine";
import { PrompterStage } from "./PrompterStage";
import type { StageSize } from "./PrompterStage";
import { usePrompterEngine } from "./usePrompterEngine";

const PREVIEW_SIZE: StageSize = { width: 1280, height: 720 };

interface PrompterPreviewProps {
  html: string;
  settings: PrompterSettings;
  live: boolean;
  onContentHeight: (height: number, width: number) => void;
}

function useScale(width: number): { ref: React.RefObject<HTMLDivElement>; scale: number } {
  const ref = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.25);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observer = new ResizeObserver(() => setScale(element.clientWidth / width));
    observer.observe(element);
    return () => observer.disconnect();
  }, [width]);
  return { ref, scale };
}

function IdlePreview({ html, settings, onContentHeight }: Omit<PrompterPreviewProps, "live">): JSX.Element {
  const { trackRef, status, contentHeight, controls } = usePrompterEngine({ html, settings, size: PREVIEW_SIZE });
  const { ref, scale } = useScale(PREVIEW_SIZE.width);
  const running = status.playing || status.countdown > 0;

  useEffect(() => onContentHeight(contentHeight, PREVIEW_SIZE.width), [contentHeight, onContentHeight]);

  return (
    <div
      ref={ref}
      className="tp-preview"
      style={{ aspectRatio: "16 / 9" }}
      onWheel={(event) => controls.scrollBy(event.deltaY / scale)}
    >
      <div className="tp-preview__scaled" style={{ transform: `scale(${scale})` }}>
        <PrompterStage
          html={html}
          settings={settings}
          size={PREVIEW_SIZE}
          countdown={status.countdown}
          trackRef={trackRef}
        />
      </div>
      <button
        type="button"
        className="tp-preview__play"
        onClick={controls.toggle}
        aria-label={running ? t("Остановить пробу") : t("Проба скорости")}
        title={running ? t("Остановить пробу") : t("Проба скорости")}
      >
        {running ? <Pause size={18} /> : <Play size={18} />}
      </button>
    </div>
  );
}

function LivePreview({ html, settings }: Pick<PrompterPreviewProps, "html" | "settings">): JSX.Element {
  const [frame, setFrame] = useState<Extract<PrompterMessage, { type: "frame" }> | null>(null);
  const size = frame?.size ?? PREVIEW_SIZE;
  const { ref, scale } = useScale(size.width);

  useEffect(
    () =>
      prompterDesktop()?.onMessage((message) => {
        if (message.type === "frame") {
          setFrame(message);
        }
      }),
    [],
  );

  function command(name: RemoteCommand): void {
    prompterDesktop()?.send({ type: "command", command: name });
  }

  const running = frame ? frame.status.playing || frame.status.countdown > 0 : false;
  return (
    <>
      <div ref={ref} className="tp-preview tp-preview--live" style={{ aspectRatio: `${size.width} / ${size.height}` }}>
        <div className="tp-preview__scaled" style={{ transform: `scale(${scale})` }}>
          <PrompterStage
            html={html}
            settings={{ ...settings, mirror_horizontal: false, mirror_vertical: false }}
            size={size}
            countdown={frame?.status.countdown ?? 0}
            offset={frame?.offset ?? 0}
          />
        </div>
      </div>
      <div className="tp-live" role="group" aria-label={t("Управление суфлёром")}>
        <span className="tp-live__label">{t("Идёт показ")}</span>
        <span className="tp-live__time">
          {formatTime(frame?.status.elapsed ?? 0)} · −{formatTime(frame?.status.remaining ?? null)}
        </span>
        <button type="button" onClick={() => command("toggle")}>
          {running ? t("Пауза") : t("Пуск")}
        </button>
        <button type="button" className="button--secondary" onClick={() => command("restart")}>
          {t("В начало")}
        </button>
        <button type="button" className="button--secondary" onClick={() => command("close")}>
          {t("Завершить")}
        </button>
      </div>
    </>
  );
}

export function PrompterPreview({ live, ...props }: PrompterPreviewProps): JSX.Element {
  return live ? <LivePreview html={props.html} settings={props.settings} /> : <IdlePreview {...props} />;
}
