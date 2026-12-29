import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import {
  FlipHorizontal2,
  FlipVertical2,
  GripHorizontal,
  Maximize,
  Minus,
  Pause,
  Play,
  Plus,
  Rewind,
  SkipBack,
  SkipForward,
  X,
} from "lucide-react";
import type { PrompterKey, PrompterSettings } from "../api/teleprompter";
import { t } from "../i18n";
import { MAX_VELOCITY, fontPixels, formatTime } from "./engine";
import type { Status } from "./engine";
import { actionFor, comboLabel, comboOf, velocityFor } from "./keys";
import { PrompterStage } from "./PrompterStage";
import type { StageSize } from "./PrompterStage";
import { usePrompterEngine } from "./usePrompterEngine";
import type { SettingsPatch } from "./usePrompterSettings";
import "./Prompter.css";

const HIDE_CONTROLS_MS = 2500;
const DRAG_THRESHOLD = 6;
const FONT_STEP = 0.5;
const PAGE_SHARE = 0.6;

interface PrompterProps {
  html: string;
  settings: PrompterSettings;
  onSettings: (patch: SettingsPatch) => void;
  onClose: () => void;
  onToggleFullscreen: () => void;
  onFrame?: (offset: number, status: Status, size: StageSize) => void;
  onResizeWindow?: (size: StageSize) => void;
  registerCommands?: (commands: { toggle: () => void; restart: () => void }) => void;
}

interface Marker {
  name: string;
  key: string;
  offset: number;
}

function viewportSize(): StageSize {
  return { width: window.innerWidth, height: window.innerHeight };
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

export function Prompter({
  html,
  settings,
  onSettings,
  onClose,
  onToggleFullscreen,
  onFrame,
  onResizeWindow,
  registerCommands,
}: PrompterProps): JSX.Element {
  const [size, setSize] = useState<StageSize>(viewportSize);
  const [awake, setAwake] = useState(true);
  const [markers, setMarkers] = useState<Marker[]>([]);
  const [touched, setTouched] = useState(false);
  const offsetRef = useRef(0);
  const hideTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const drag = useRef<{ y: number; moved: boolean } | null>(null);

  const handleFrame = useCallback(
    (offset: number, status: Status): void => {
      offsetRef.current = offset;
      onFrame?.(offset, status, size);
    },
    [onFrame, size],
  );
  const { trackRef, status, contentHeight, controls } = usePrompterEngine({
    html,
    settings,
    size,
    onFrame: handleFrame,
  });
  const running = status.playing || status.countdown > 0;

  const restart = useCallback((): void => {
    controls.pause();
    controls.jumpTo(0);
  }, [controls]);

  const toggle = useCallback((): void => {
    setTouched(true);
    controls.toggle();
  }, [controls]);

  useEffect(() => registerCommands?.({ toggle, restart }), [registerCommands, restart, toggle]);

  useEffect(() => {
    const onResize = (): void => setSize(viewportSize());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  useLayoutEffect(() => {
    const track = trackRef.current;
    if (!track) {
      return;
    }
    const found = [...track.querySelectorAll<HTMLElement>("[data-marker]")];
    setMarkers(
      found.map((element) => ({
        name: element.dataset.marker || t("Метка"),
        key: element.dataset.key ?? "",
        offset: element.offsetTop,
      })),
    );
  }, [contentHeight, html, trackRef]);

  const showControls = useCallback((): void => {
    setAwake(true);
    clearTimeout(hideTimer.current);
    if (running) {
      hideTimer.current = setTimeout(() => setAwake(false), HIDE_CONTROLS_MS);
    }
  }, [running]);

  useEffect(() => {
    showControls();
    return () => clearTimeout(hideTimer.current);
  }, [showControls]);

  const jumpMarker = useCallback(
    (direction: 1 | -1): void => {
      const line = fontPixels(settings, size.width) * settings.line_height;
      const here = offsetRef.current;
      const target =
        direction === 1
          ? markers.find((marker) => marker.offset > here + line / 2)
          : [...markers].reverse().find((marker) => marker.offset < here - line / 2);
      if (target) {
        controls.jumpTo(target.offset);
      }
    },
    [controls, markers, settings, size.width],
  );

  const setVelocity = useCallback(
    (velocity: number): void => onSettings({ velocity: clamp(velocity, 0, MAX_VELOCITY) }),
    [onSettings],
  );

  useEffect(() => {
    const actions: Record<PrompterKey, () => void> = {
      toggle,
      faster: () => setVelocity(settings.velocity + 1),
      slower: () => setVelocity(settings.velocity - 1),
      reverse: controls.reverse,
      fast_forward: () => controls.hold(1),
      rewind: () => controls.hold(-1),
      page_forward: () => controls.scrollBy(size.height * PAGE_SHARE),
      page_back: () => controls.scrollBy(-size.height * PAGE_SHARE),
      next_marker: () => jumpMarker(1),
      previous_marker: () => jumpMarker(-1),
      restart,
      fullscreen: onToggleFullscreen,
    };
    const repeatable = new Set<PrompterKey>(["faster", "slower", "page_forward", "page_back"]);

    function onKeyDown(event: KeyboardEvent): void {
      const combo = comboOf(event);
      if (!combo) {
        return;
      }
      if (combo === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }
      const action = actionFor(combo, settings.keys);
      const marker = markers.find((item) => item.key === combo);
      const velocity = velocityFor(combo);
      if (!action && !marker && velocity === null) {
        return;
      }
      event.preventDefault();
      if (action) {
        if (!event.repeat || repeatable.has(action)) {
          actions[action]();
        }
      } else if (marker) {
        controls.jumpTo(marker.offset);
      } else if (velocity !== null) {
        setVelocity(velocity);
      }
    }

    function onKeyUp(event: KeyboardEvent): void {
      const holds = [settings.keys.fast_forward, settings.keys.rewind];
      if (holds.some((combo) => combo.split("+").pop() === event.code)) {
        controls.hold(0);
      }
    }

    const release = (): void => controls.hold(0);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", release);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", release);
    };
  }, [controls, jumpMarker, markers, onClose, onToggleFullscreen, restart, setVelocity, settings, size.height, toggle]);

  function onPointerDown(event: ReactPointerEvent<HTMLDivElement>): void {
    if (event.button === 0) {
      drag.current = { y: event.clientY, moved: false };
      event.currentTarget.setPointerCapture(event.pointerId);
    }
  }

  function onPointerMove(event: ReactPointerEvent<HTMLDivElement>): void {
    const state = drag.current;
    if (!state) {
      return;
    }
    const delta = event.clientY - state.y;
    if (state.moved || Math.abs(delta) > DRAG_THRESHOLD) {
      controls.scrollBy(settings.mirror_vertical ? delta : -delta);
      drag.current = { y: event.clientY, moved: true };
    }
  }

  function onPointerUp(): void {
    const state = drag.current;
    drag.current = null;
    if (state && !state.moved) {
      toggle();
    }
  }

  function dragReadingLine(event: ReactPointerEvent<HTMLButtonElement>): void {
    if (event.buttons !== 1) {
      return;
    }
    const share = (event.clientY / size.height) * 100;
    onSettings({ reading_line: Math.round(clamp(settings.mirror_vertical ? 100 - share : share, 5, 95)) });
  }

  function dragCorner(event: ReactPointerEvent<HTMLButtonElement>): void {
    if (event.buttons === 1) {
      onResizeWindow?.({ width: Math.round(event.clientX + 12), height: Math.round(event.clientY + 12) });
    }
  }

  const lineShare = settings.mirror_vertical ? 100 - settings.reading_line : settings.reading_line;

  return (
    <div
      className={`tp-prompter${awake || !running ? "" : " tp-prompter--quiet"}`}
      onPointerMove={showControls}
      onWheel={(event) => controls.scrollBy(event.deltaY)}
    >
      <div
        className="tp-prompter__surface"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={() => (drag.current = null)}
      >
        <PrompterStage html={html} settings={settings} size={size} countdown={status.countdown} trackRef={trackRef} />
      </div>

      <div className="tp-prompter__progress" style={{ width: `${status.percent}%` }} />

      <button
        type="button"
        className="tp-prompter__line"
        style={{ top: `${lineShare}%` }}
        aria-label={t("Перетащите строку чтения")}
        title={t("Перетащите строку чтения")}
        onPointerDown={(event) => event.currentTarget.setPointerCapture(event.pointerId)}
        onPointerMove={dragReadingLine}
      >
        <GripHorizontal size={18} />
      </button>

      <div className="tp-prompter__top">
        <span className="tp-prompter__drag" />
        <button type="button" className="tp-key" onClick={onToggleFullscreen} aria-label={t("Во весь экран")}>
          <Maximize size={18} />
        </button>
        <button type="button" className="tp-key" onClick={onClose} aria-label={t("Закрыть суфлёр")}>
          <X size={20} />
        </button>
      </div>

      {!touched && !running && (
        <p className="tp-prompter__hint">
          {t("Нажмите «{key}» или коснитесь экрана, чтобы начать", { key: comboLabel(settings.keys.toggle) })}
        </p>
      )}

      <div className="tp-prompter__panel" role="toolbar" aria-label={t("Управление суфлёром")}>
        <div className="tp-prompter__group">
          <button type="button" className="tp-key" onClick={restart} aria-label={t("В начало")}>
            <Rewind size={18} />
          </button>
          {markers.length > 0 && (
            <button type="button" className="tp-key" onClick={() => jumpMarker(-1)} aria-label={t("Предыдущая метка")}>
              <SkipBack size={18} />
            </button>
          )}
          <button
            type="button"
            className="tp-key tp-key--play"
            onClick={toggle}
            aria-label={running ? t("Пауза") : t("Пуск")}
          >
            {running ? <Pause size={24} /> : <Play size={24} />}
          </button>
          {markers.length > 0 && (
            <>
              <button type="button" className="tp-key" onClick={() => jumpMarker(1)} aria-label={t("Следующая метка")}>
                <SkipForward size={18} />
              </button>
              <select
                className="tp-prompter__markers"
                value=""
                aria-label={t("Перейти к метке")}
                onChange={(event) => controls.jumpTo(markers[Number(event.target.value)]?.offset ?? 0)}
              >
                <option value="">{t("Метки")}</option>
                {markers.map((marker, index) => (
                  <option key={index} value={index}>
                    {marker.name}
                  </option>
                ))}
              </select>
            </>
          )}
        </div>

        <div className="tp-prompter__group">
          <button
            type="button"
            className="tp-key"
            onClick={() => setVelocity(settings.velocity - 1)}
            aria-label={t("Медленнее")}
          >
            <Minus size={18} />
          </button>
          <span className="tp-prompter__value">
            <small>{t("Скорость")}</small>
            {status.direction === -1 ? "−" : ""}
            {settings.velocity}
          </span>
          <button
            type="button"
            className="tp-key"
            onClick={() => setVelocity(settings.velocity + 1)}
            aria-label={t("Быстрее")}
          >
            <Plus size={18} />
          </button>
        </div>

        <div className="tp-prompter__group">
          <button
            type="button"
            className="tp-key"
            onClick={() => onSettings({ font_size: clamp(settings.font_size - FONT_STEP, 2, 20) })}
            aria-label={t("Меньше шрифт")}
          >
            <Minus size={18} />
          </button>
          <span className="tp-prompter__value">
            <small>{t("Шрифт")}</small>
            {settings.font_size}
          </span>
          <button
            type="button"
            className="tp-key"
            onClick={() => onSettings({ font_size: clamp(settings.font_size + FONT_STEP, 2, 20) })}
            aria-label={t("Крупнее шрифт")}
          >
            <Plus size={18} />
          </button>
        </div>

        <div className="tp-prompter__group">
          <button
            type="button"
            className="tp-key"
            aria-pressed={settings.mirror_horizontal}
            onClick={() => onSettings({ mirror_horizontal: !settings.mirror_horizontal })}
            aria-label={t("Отразить по горизонтали")}
          >
            <FlipHorizontal2 size={18} />
          </button>
          <button
            type="button"
            className="tp-key"
            aria-pressed={settings.mirror_vertical}
            onClick={() => onSettings({ mirror_vertical: !settings.mirror_vertical })}
            aria-label={t("Отразить по вертикали")}
          >
            <FlipVertical2 size={18} />
          </button>
        </div>
      </div>

      {settings.show_timer && (
        <div className="tp-prompter__timer">
          {formatTime(status.elapsed)} · −{formatTime(status.remaining)}
        </div>
      )}

      {onResizeWindow && (
        <button
          type="button"
          className="tp-prompter__corner"
          aria-label={t("Размер окна")}
          title={t("Размер окна")}
          onPointerDown={(event) => event.currentTarget.setPointerCapture(event.pointerId)}
          onPointerMove={dragCorner}
        />
      )}
    </div>
  );
}
