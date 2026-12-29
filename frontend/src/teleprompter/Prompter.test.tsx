import { StrictMode, useState } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PrompterSettings } from "../api/teleprompter";
import { Prompter } from "./Prompter";
import type { Status } from "./engine";
import { TEST_SETTINGS, fakeFrames, stubTextLayout } from "./testSupport";

const HTML =
  '<div>начало<span data-marker="Первая" data-key="KeyQ"></span></div>' +
  '<div>середина<span data-marker="Вторая" data-key=""></span></div>';
const OFFSETS = { Первая: 300, Вторая: 900 };

const onClose = vi.fn();
const onFullscreen = vi.fn();
const onResize = vi.fn();
const onFrame = vi.fn<(offset: number, status: Status) => void>();
let saved: PrompterSettings = TEST_SETTINGS;

function Harness({ patch, html }: { patch: Partial<PrompterSettings>; html: string }): JSX.Element {
  const [settings, setSettings] = useState<PrompterSettings>({ ...TEST_SETTINGS, ...patch });
  saved = settings;
  return (
    <Prompter
      html={html}
      settings={settings}
      onSettings={(change) => setSettings((value) => ({ ...value, ...change }))}
      onClose={onClose}
      onToggleFullscreen={onFullscreen}
      onFrame={onFrame}
      onResizeWindow={onResize}
    />
  );
}

function show(patch: Partial<PrompterSettings> = {}, html = HTML): HTMLElement {
  return render(
    <StrictMode>
      <Harness patch={patch} html={html} />
    </StrictMode>,
  ).container;
}

function press(code: string, init: KeyboardEventInit = {}): void {
  fireEvent.keyDown(window, { code, ...init });
}

async function pass(milliseconds: number): Promise<void> {
  for (let left = milliseconds; left > 0; left -= 100) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
  }
}

function offset(): number {
  return onFrame.mock.lastCall?.[0] ?? Number.NaN;
}

function status(): Status | undefined {
  return onFrame.mock.lastCall?.[1];
}

function surface(container: HTMLElement): Element {
  return container.querySelector(".tp-prompter__surface") as Element;
}

beforeEach(() => {
  fakeFrames();
  stubTextLayout(3000, OFFSETS);
  [onClose, onFullscreen, onResize, onFrame].forEach((mock) => mock.mockReset());
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("показ суфлёра", () => {
  it("отсчёт сменяется прокруткой, пауза останавливает текст", async () => {
    show({ countdown_enabled: true, countdown_seconds: 2 });
    press("Space");
    expect(screen.getByRole("timer").textContent).toBe("2");
    await pass(1500);
    expect(offset()).toBe(0);
    await pass(2500);
    expect(screen.queryByRole("timer")).toBeNull();
    expect(offset()).toBeGreaterThan(20);
    press("Space");
    await pass(1500);
    const stopped = offset();
    await pass(2000);
    expect(offset()).toBe(stopped);
    expect(screen.getByRole("button", { name: "Пуск" })).toBeTruthy();
  });

  it("при нулевой скорости стоит на месте и не знает, сколько осталось", async () => {
    show({ velocity: 0 });
    press("Space");
    await pass(3000);
    expect(offset()).toBe(0);
    expect(status()).toMatchObject({ playing: true, remaining: null });
    expect(screen.getByText(/−∞/)).toBeTruthy();
  });

  it("скорость и шрифт не выходят за границы", () => {
    show({ velocity: 20, font_size: 2 });
    fireEvent.click(screen.getByRole("button", { name: "Быстрее" }));
    fireEvent.click(screen.getByRole("button", { name: "Меньше шрифт" }));
    expect(saved).toMatchObject({ velocity: 20, font_size: 2 });
    press("Digit1");
    press("ArrowUp");
    press("ArrowUp", { repeat: true });
    expect(saved.velocity).toBe(0);
    press("ArrowDown", { repeat: true });
    expect(saved.velocity).toBe(1);
  });

  it("клавиши меток, соседние метки и своя клавиша метки", () => {
    show();
    press("PageDown", { ctrlKey: true });
    expect(offset()).toBe(300);
    press("PageDown", { ctrlKey: true });
    expect(offset()).toBe(900);
    press("PageDown", { ctrlKey: true });
    expect(offset()).toBe(900);
    press("PageUp", { ctrlKey: true });
    expect(offset()).toBe(300);
    press("Home");
    expect(offset()).toBe(0);
    press("KeyQ");
    expect(offset()).toBe(300);
    fireEvent.change(screen.getByRole("combobox", { name: "Перейти к метке" }), { target: { value: "1" } });
    expect(offset()).toBe(900);
  });

  it("без меток их кнопок нет, а клавиши меток ничего не делают", () => {
    show({}, "<div>просто текст</div>");
    expect(screen.queryByRole("combobox")).toBeNull();
    press("PageDown", { ctrlKey: true });
    expect(offset()).toBe(0);
  });

  it("постраничная прокрутка упирается в начало и конец", () => {
    show();
    press("PageUp");
    expect(offset()).toBe(0);
    for (let page = 0; page < 20; page += 1) {
      press("PageDown", { repeat: page > 0 });
    }
    const end = offset();
    expect(end).toBeCloseTo(3000 - (window.innerWidth * TEST_SETTINGS.font_size) / 100);
    press("PageDown");
    expect(offset()).toBe(end);
    expect(status()?.percent).toBe(100);
  });

  it("перемотка идёт, пока клавиша нажата, и гаснет при потере фокуса", async () => {
    show();
    press("KeyF");
    await pass(500);
    const reached = offset();
    expect(reached).toBeGreaterThan(50);
    fireEvent.keyUp(window, { code: "KeyF" });
    await pass(1500);
    const rested = offset();
    await pass(1000);
    expect(offset()).toBe(rested);
    press("KeyR");
    await pass(300);
    fireEvent.blur(window);
    await pass(1500);
    const released = offset();
    expect(released).toBeLessThan(rested);
    await pass(500);
    expect(offset()).toBe(released);
  });

  it("обратный ход меняет направление на лету", async () => {
    show();
    press("KeyQ");
    press("Space");
    press("KeyI");
    await pass(2000);
    expect(offset()).toBeLessThan(300);
    expect(status()?.direction).toBe(-1);
  });

  it("удержание клавиши пуска не дёргает паузу", async () => {
    show();
    press("Space");
    press("Space", { repeat: true });
    await pass(300);
    expect(status()?.playing).toBe(true);
  });

  it("касание запускает, перетаскивание двигает текст, а в зеркале наоборот", () => {
    const container = show();
    const target = surface(container);
    fireEvent.pointerDown(target, { button: 0, clientY: 500 });
    fireEvent.pointerMove(target, { clientY: 400 });
    fireEvent.pointerUp(target);
    expect(offset()).toBe(100);
    expect(status()?.playing).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Отразить по вертикали" }));
    fireEvent.pointerDown(target, { button: 0, clientY: 400 });
    fireEvent.pointerMove(target, { clientY: 450 });
    fireEvent.pointerUp(target);
    expect(offset()).toBe(150);
    fireEvent.pointerDown(target, { button: 0, clientY: 400 });
    fireEvent.pointerMove(target, { clientY: 403 });
    fireEvent.pointerUp(target);
    expect(status()?.playing).toBe(true);
  });

  it("правая кнопка и отменённое касание не запускают показ", () => {
    const target = surface(show());
    fireEvent.pointerDown(target, { button: 2, clientY: 10 });
    fireEvent.pointerUp(target);
    fireEvent.pointerDown(target, { button: 0, clientY: 10 });
    fireEvent.pointerCancel(target);
    fireEvent.pointerUp(target);
    expect(status()?.playing).toBe(false);
  });

  it("строка чтения двигается мышью в пределах экрана и учитывает зеркало", () => {
    show();
    const line = screen.getByRole("button", { name: "Перетащите строку чтения" });
    fireEvent.pointerMove(line, { buttons: 0, clientY: 0 });
    expect(saved.reading_line).toBe(TEST_SETTINGS.reading_line);
    fireEvent.pointerDown(line);
    fireEvent.pointerMove(line, { buttons: 1, clientY: 0 });
    expect(saved.reading_line).toBe(5);
    fireEvent.click(screen.getByRole("button", { name: "Отразить по вертикали" }));
    fireEvent.pointerMove(line, { buttons: 1, clientY: window.innerHeight * 0.25 });
    expect(saved.reading_line).toBe(75);
  });

  it("зеркало отражает сцену по обеим осям", () => {
    const container = show();
    fireEvent.click(screen.getByRole("button", { name: "Отразить по горизонтали" }));
    fireEvent.click(screen.getByRole("button", { name: "Отразить по вертикали" }));
    expect((container.querySelector(".tp-stage") as HTMLElement).style.transform).toBe("scale(-1, -1)");
  });

  it("смена размера окна сохраняет относительное место", () => {
    show();
    press("KeyQ");
    const before = status()?.percent;
    vi.stubGlobal("innerWidth", 2048);
    fireEvent(window, new Event("resize"));
    expect(status()?.percent).toBe(before);
    vi.unstubAllGlobals();
  });

  it("окно нулевого размера не даёт нечисловых значений", async () => {
    vi.stubGlobal("innerWidth", 0);
    vi.stubGlobal("innerHeight", 0);
    stubTextLayout(0);
    show();
    press("Space");
    await pass(500);
    expect(offset()).toBe(0);
    expect(status()).toMatchObject({ playing: false, percent: 0, remaining: null });
    vi.unstubAllGlobals();
  });

  it("Esc закрывает, полный экран и угол окна передаются наружу", () => {
    show();
    press("Escape");
    press("F11");
    press("ControlLeft");
    press("KeyZ");
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(onFullscreen).toHaveBeenCalledTimes(1);
    const corner = screen.getByRole("button", { name: "Размер окна" });
    fireEvent.pointerMove(corner, { buttons: 0, clientX: 5, clientY: 5 });
    fireEvent.pointerDown(corner);
    fireEvent.pointerMove(corner, { buttons: 1, clientX: 600.4, clientY: 300 });
    expect(onResize.mock.calls).toEqual([[{ width: 612, height: 312 }]]);
  });

  it("после закрытия больше не двигается и не слушает клавиши", async () => {
    show();
    press("Space");
    await pass(300);
    cleanup();
    onFrame.mockClear();
    press("Space");
    await pass(500);
    expect(onFrame).not.toHaveBeenCalled();
  });
});
