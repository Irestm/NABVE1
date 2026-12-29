import { describe, expect, it } from "vitest";
import type { PrompterSettings } from "../api/teleprompter";
import { IDLE_MOTION, advance, clampOffset, describe as describeMotion, formatTime, isMoving, pixelsPerSecond, togglePlay } from "./engine";
import type { Motion, Track } from "./engine";

const SETTINGS = {
  font_size: 5,
  velocity: 3,
  base_speed: 1,
  curve: 1,
  at_end: "stop",
  loop_delay: 2,
} as PrompterSettings;
const TRACK: Track = { max: 100, pace: 20, font: 50 };

function run(motion: Motion, seconds: number, settings: PrompterSettings = SETTINGS): Motion {
  let current = motion;
  for (let step = 0; step < Math.round(seconds / 0.05); step += 1) {
    current = advance(current, 0.05, TRACK, settings);
  }
  return current;
}

describe("движок суфлёра", () => {
  it("скорость растёт со ступенью и пропорциональна ширине экрана", () => {
    const slow = pixelsPerSecond(SETTINGS, 1000);
    expect(pixelsPerSecond({ ...SETTINGS, velocity: 6 }, 1000)).toBeCloseTo(slow * 2);
    expect(pixelsPerSecond(SETTINGS, 2000)).toBeCloseTo(slow * 2);
    expect(pixelsPerSecond({ ...SETTINGS, velocity: 0 }, 1000)).toBe(0);
  });

  it("сначала отсчёт, потом движение", () => {
    const started = togglePlay(IDLE_MOTION, TRACK.max, 3);
    expect(started.playing).toBe(false);
    expect(run(started, 2.9).offset).toBe(0);
    const moving = run(started, 5);
    expect(moving.playing).toBe(true);
    expect(moving.offset).toBeGreaterThan(20);
  });

  it("пауза отменяет отсчёт, продолжение с середины идёт без него", () => {
    const paused = togglePlay(togglePlay(IDLE_MOTION, TRACK.max, 3), TRACK.max, 3);
    expect(paused).toMatchObject({ playing: false, countdown: 0 });
    expect(togglePlay({ ...paused, offset: 40 }, TRACK.max, 3)).toMatchObject({ playing: true, countdown: 0 });
  });

  it("в конце останавливается и по пуску начинает сначала", () => {
    const finished = run({ ...IDLE_MOTION, playing: true }, 8);
    expect(finished).toMatchObject({ playing: false, offset: 100 });
    expect(togglePlay(finished, TRACK.max, 0)).toMatchObject({ playing: true, offset: 0, elapsed: 0 });
  });

  it("в режиме повтора ждёт и возвращается в начало", () => {
    const settings = { ...SETTINGS, at_end: "loop" } as PrompterSettings;
    const atEnd = { ...IDLE_MOTION, playing: true, offset: 100 };
    expect(run(atEnd, 1.5, settings).offset).toBe(100);
    const repeated = run(atEnd, 2.5, settings);
    expect(repeated.playing).toBe(true);
    expect(repeated.offset).toBeLessThan(20);
  });

  it("обратный ход останавливается в начале", () => {
    const back = run({ ...IDLE_MOTION, playing: true, direction: -1, offset: 30 }, 4);
    expect(back).toMatchObject({ playing: false, offset: 0, direction: 1 });
  });

  it("удержание перемотки двигает и на паузе, после отпускания текст замирает", () => {
    const held = run({ ...IDLE_MOTION, hold: 1 }, 0.3);
    expect(held.offset).toBeGreaterThan(50);
    expect(run({ ...held, hold: 0 }, 2).speed).toBe(0);
  });

  it("считает оставшееся время", () => {
    expect(describeMotion({ ...IDLE_MOTION, offset: 40 }, TRACK)).toMatchObject({ remaining: 3, percent: 40 });
    expect(describeMotion(IDLE_MOTION, { ...TRACK, pace: 0 }).remaining).toBeNull();
    expect([formatTime(65), formatTime(3725), formatTime(null)]).toEqual(["1:05", "1:02:05", "∞"]);
  });

  it("короткий текст сразу заканчивается, а в повторе ждёт", () => {
    const empty: Track = { max: 0, pace: 20, font: 50 };
    const started = togglePlay(IDLE_MOTION, 0, 0);
    expect(advance(started, 0.05, empty, SETTINGS)).toMatchObject({ playing: false, offset: 0, speed: 0 });
    const looped = advance(started, 0.05, empty, { ...SETTINGS, at_end: "loop" } as PrompterSettings);
    expect(looped).toMatchObject({ playing: true, offset: 0 });
    expect(describeMotion(looped, empty)).toMatchObject({ percent: 0, remaining: 0 });
  });

  it("повтор без паузы сразу возвращает в начало", () => {
    const settings = { ...SETTINGS, at_end: "loop", loop_delay: 0 } as PrompterSettings;
    const atEnd = { ...IDLE_MOTION, playing: true, offset: 100 };
    expect(advance(atEnd, 0.05, TRACK, settings)).toMatchObject({ playing: true, offset: 0, endWait: 0 });
  });

  it("перемотка в конце не останавливает показ и не копит ожидание", () => {
    const held = advance({ ...IDLE_MOTION, playing: true, hold: 1, offset: 100 }, 0.05, TRACK, SETTINGS);
    expect(held).toMatchObject({ playing: true, offset: 100, endWait: 0 });
  });

  it("смещение держится в границах, движение видно по любому признаку", () => {
    expect([clampOffset(-5, 100), clampOffset(500, 100), clampOffset(5, 0)]).toEqual([0, 100, 0]);
    expect(isMoving(IDLE_MOTION)).toBe(false);
    for (const change of [{ playing: true }, { hold: -1 as const }, { speed: 1 }, { countdown: 1 }]) {
      expect(isMoving({ ...IDLE_MOTION, ...change })).toBe(true);
    }
  });

  it("обратный ход считает остаток до начала", () => {
    expect(describeMotion({ ...IDLE_MOTION, direction: -1, offset: 40 }, TRACK).remaining).toBe(2);
    expect([formatTime(0), formatTime(59.9), formatTime(3600)]).toEqual(["0:00", "0:59", "1:00:00"]);
  });
});
