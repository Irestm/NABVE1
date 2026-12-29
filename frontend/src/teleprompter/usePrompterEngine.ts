import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import type { PrompterSettings } from "../api/teleprompter";
import {
  IDLE_MOTION,
  advance,
  clampOffset,
  describe,
  fontPixels,
  isMoving,
  pixelsPerSecond,
  togglePlay,
} from "./engine";
import type { Motion, Status, Track } from "./engine";
import type { StageSize } from "./PrompterStage";

const MAX_FRAME_SECONDS = 0.1;

export interface PrompterControls {
  toggle: () => void;
  pause: () => void;
  reverse: () => void;
  hold: (direction: -1 | 0 | 1) => void;
  scrollBy: (pixels: number) => void;
  jumpTo: (offset: number) => void;
}

export interface PrompterEngine {
  trackRef: RefObject<HTMLDivElement>;
  status: Status;
  contentHeight: number;
  controls: PrompterControls;
}

interface EngineOptions {
  html: string;
  settings: PrompterSettings;
  size: StageSize;
  onFrame?: (offset: number, status: Status) => void;
}

function sameStatus(a: Status, b: Status): boolean {
  return (Object.keys(a) as (keyof Status)[]).every((key) => a[key] === b[key]);
}

export function usePrompterEngine({ html, settings, size, onFrame }: EngineOptions): PrompterEngine {
  const trackRef = useRef<HTMLDivElement>(null);
  const motion = useRef<Motion>(IDLE_MOTION);
  const track = useRef<Track>({ max: 0, pace: 0, font: 0 });
  const latest = useRef({ settings, onFrame });
  const frame = useRef(0);
  const lastTime = useRef(0);
  const measuredHtml = useRef(html);
  const [status, setStatus] = useState<Status>(() => describe(IDLE_MOTION, track.current));
  const [contentHeight, setContentHeight] = useState(0);

  const publish = useCallback((): void => {
    const { offset } = motion.current;
    if (trackRef.current) {
      trackRef.current.style.transform = `translate3d(0, ${-offset}px, 0)`;
    }
    const next = describe(motion.current, track.current);
    setStatus((previous) => (sameStatus(previous, next) ? previous : next));
    latest.current.onFrame?.(offset, next);
  }, []);

  const wake = useCallback((): void => {
    publish();
    if (frame.current !== 0 || !isMoving(motion.current)) {
      return;
    }
    lastTime.current = performance.now();
    const tick = (now: number): void => {
      const seconds = Math.min(Math.max(now - lastTime.current, 0) / 1000, MAX_FRAME_SECONDS);
      lastTime.current = now;
      motion.current = advance(motion.current, seconds, track.current, latest.current.settings);
      publish();
      frame.current = isMoving(motion.current) ? requestAnimationFrame(tick) : 0;
    };
    frame.current = requestAnimationFrame(tick);
  }, [publish]);

  const change = useCallback(
    (update: (current: Motion) => Motion): void => {
      motion.current = update(motion.current);
      wake();
    },
    [wake],
  );

  const measure = useCallback((textChanged: boolean): void => {
    const height = trackRef.current?.offsetHeight ?? 0;
    const current = latest.current.settings;
    const font = fontPixels(current, size.width);
    const previous = track.current;
    const max = Math.max(0, height - font * current.line_height);
    track.current = { max, pace: pixelsPerSecond(current, size.width), font };
    if (previous.max > 0 && previous.max !== max) {
      const { offset } = motion.current;
      motion.current = {
        ...motion.current,
        offset: clampOffset(textChanged ? offset : (offset / previous.max) * max, max),
      };
    }
    setContentHeight(height);
    publish();
  }, [publish, size.width]);

  useLayoutEffect(() => {
    latest.current = { settings, onFrame };
    measure(measuredHtml.current !== html);
    measuredHtml.current = html;
  }, [html, measure, onFrame, settings]);

  useEffect(() => {
    if (!trackRef.current || typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observer = new ResizeObserver(() => measure(false));
    observer.observe(trackRef.current);
    return () => observer.disconnect();
  }, [measure]);

  useEffect(
    () => () => {
      cancelAnimationFrame(frame.current);
      frame.current = 0;
    },
    [],
  );

  const controls = useMemo<PrompterControls>(
    () => ({
      toggle: () => {
        const current = latest.current.settings;
        const countdown = current.countdown_enabled ? current.countdown_seconds : 0;
        change((value) => togglePlay(value, track.current.max, countdown));
      },
      pause: () => change((value) => ({ ...value, playing: false, countdown: 0, hold: 0 })),
      reverse: () => change((value) => ({ ...value, direction: value.direction === 1 ? -1 : 1 })),
      hold: (direction) =>
        change((value) => (value.hold === direction ? value : { ...value, hold: direction, countdown: 0 })),
      scrollBy: (pixels) =>
        change((value) => ({ ...value, offset: clampOffset(value.offset + pixels, track.current.max) })),
      jumpTo: (offset) => change((value) => ({ ...value, offset: clampOffset(offset, track.current.max), speed: 0 })),
    }),
    [change],
  );

  return { trackRef, status, contentHeight, controls };
}
