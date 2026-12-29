import type { PrompterSettings } from "../api/teleprompter";

export interface Motion {
  offset: number;
  speed: number;
  playing: boolean;
  direction: 1 | -1;
  hold: -1 | 0 | 1;
  countdown: number;
  elapsed: number;
  endWait: number;
}

export interface Track {
  max: number;
  pace: number;
  font: number;
}

export interface Status {
  playing: boolean;
  direction: 1 | -1;
  countdown: number;
  elapsed: number;
  remaining: number | null;
  percent: number;
}

export const MAX_VELOCITY = 20;
const EM_PER_SECOND = 0.12;
const HOLD_EM_PER_SECOND = 12;
const EASING_PER_SECOND = 10;

export const IDLE_MOTION: Motion = {
  offset: 0,
  speed: 0,
  playing: false,
  direction: 1,
  hold: 0,
  countdown: 0,
  elapsed: 0,
  endWait: 0,
};

export function fontPixels(settings: PrompterSettings, width: number): number {
  return (width * settings.font_size) / 100;
}

export function pixelsPerSecond(settings: PrompterSettings, width: number): number {
  return (
    fontPixels(settings, width) * EM_PER_SECOND * settings.base_speed * Math.pow(settings.velocity, settings.curve)
  );
}

export function clampOffset(offset: number, max: number): number {
  return Math.min(Math.max(offset, 0), max);
}

export function isMoving(motion: Motion): boolean {
  return motion.playing || motion.hold !== 0 || motion.speed !== 0 || motion.countdown > 0;
}

export function togglePlay(motion: Motion, max: number, countdownSeconds: number): Motion {
  if (motion.playing || motion.countdown > 0) {
    return { ...motion, playing: false, countdown: 0, endWait: 0 };
  }
  const finished = motion.direction === 1 && motion.offset >= max;
  const offset = finished ? 0 : motion.offset;
  const elapsed = offset === 0 ? 0 : motion.elapsed;
  const direction = offset === 0 ? 1 : motion.direction;
  const next = { ...motion, offset, elapsed, direction, endWait: 0 } satisfies Motion;
  return offset === 0 && countdownSeconds > 0 ? { ...next, countdown: countdownSeconds } : { ...next, playing: true };
}

export function advance(motion: Motion, seconds: number, track: Track, settings: PrompterSettings): Motion {
  if (motion.countdown > 0) {
    const countdown = Math.max(0, motion.countdown - seconds);
    return { ...motion, countdown, playing: countdown === 0 };
  }
  const hold = motion.hold * track.font * HOLD_EM_PER_SECOND;
  const target = hold || (motion.playing ? motion.direction * track.pace : 0);
  let speed = motion.speed + (target - motion.speed) * Math.min(1, seconds * EASING_PER_SECOND);
  if (target === 0 && Math.abs(speed) < 1) {
    speed = 0;
  }
  const next: Motion = {
    ...motion,
    speed,
    offset: clampOffset(motion.offset + speed * seconds, track.max),
    elapsed: motion.elapsed + (motion.playing ? seconds : 0),
  };
  if (!next.playing || next.hold !== 0) {
    return next;
  }
  if (next.direction === -1) {
    return next.offset > 0 ? next : { ...next, playing: false, direction: 1, speed: 0 };
  }
  if (next.offset < track.max) {
    return { ...next, endWait: 0 };
  }
  if (settings.at_end === "stop") {
    return { ...next, playing: false, speed: 0 };
  }
  const endWait = next.endWait + seconds;
  return endWait >= settings.loop_delay ? { ...next, offset: 0, speed: 0, endWait: 0 } : { ...next, endWait };
}

export function describe(motion: Motion, track: Track): Status {
  const left = motion.direction === 1 ? track.max - motion.offset : motion.offset;
  return {
    playing: motion.playing,
    direction: motion.direction,
    countdown: Math.ceil(motion.countdown),
    elapsed: Math.floor(motion.elapsed),
    remaining: track.pace > 0 ? Math.ceil(left / track.pace) : null,
    percent: track.max > 0 ? Math.round((motion.offset / track.max) * 100) : 0,
  };
}

export function formatTime(seconds: number | null): string {
  if (seconds === null) {
    return "∞";
  }
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = String(Math.floor(seconds % 60)).padStart(2, "0");
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}
