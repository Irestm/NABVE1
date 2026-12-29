import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PrompterSettings } from "../api/teleprompter";
import { SettingsPane } from "./SettingsPane";
import type { ScreenChoice } from "./SettingsPane";
import type { PrompterDisplay } from "./desktop";
import type { SettingsPatch } from "./usePrompterSettings";
import { TEST_SETTINGS, sliderOf } from "./testSupport";

const DISPLAYS: PrompterDisplay[] = [
  { id: 1, label: "Ноутбук", width: 1920, height: 1080, primary: true },
  { id: 2, label: "", width: 1280, height: 720, primary: false },
];

const onChange = vi.fn<(patch: SettingsPatch) => void>();
const onScreens = vi.fn<(choice: ScreenChoice) => void>();

interface Options {
  patch?: Partial<PrompterSettings>;
  screens?: ScreenChoice;
  desktop?: boolean;
}

function show({ patch = {}, screens = { displayId: null, copies: [] }, desktop = true }: Options = {}): void {
  render(
    <SettingsPane
      settings={{ ...TEST_SETTINGS, ...patch }}
      onChange={onChange}
      displays={DISPLAYS}
      screens={screens}
      onScreens={onScreens}
      desktop={desktop}
    />,
  );
}

beforeEach(() => {
  onChange.mockReset();
  onScreens.mockReset();
});

afterEach(cleanup);

describe("настройки суфлёра", () => {
  it.each([
    ["Скорость", "7", { velocity: 7 }],
    ["Множитель скорости", "2.5", { base_speed: 2.5 }],
    ["Рост между ступенями", "2", { curve: 2 }],
    ["Размер шрифта", "8.5", { font_size: 8.5 }],
    ["Ширина текста", "50", { text_width: 50 }],
    ["Высота строки", "2", { line_height: 2 }],
    ["Между буквами", "0.1", { letter_spacing: 0.1 }],
    ["Между словами", "0.5", { word_spacing: 0.5 }],
    ["Непрозрачность фона", "0", { background_opacity: 0 }],
    ["Положение", "60", { reading_line: 60 }],
  ])("ползунок «%s» меняет только своё значение", (label, value, expected) => {
    show();
    fireEvent.change(sliderOf(label), { target: { value } });
    expect(onChange.mock.calls).toEqual([[expected]]);
  });

  it.each([
    ["Приглушать остальной текст", { focus_fade: false }],
    ["Отразить по горизонтали", { mirror_horizontal: true }],
    ["Отразить по вертикали", { mirror_vertical: true }],
    ["Во весь экран", { fullscreen: true }],
    ["Поверх других окон", { always_on_top: false }],
    ["Отсчёт перед стартом", { countdown_enabled: true }],
    ["Показывать время", { show_timer: false }],
  ])("переключатель «%s» меняет только своё значение", (label, expected) => {
    show();
    fireEvent.click(screen.getByRole("checkbox", { name: label }));
    expect(onChange.mock.calls).toEqual([[expected]]);
  });

  it.each([
    ["Шрифт", "mono", { font_family: "mono" }],
    ["Указатель", "bar", { pointers: "bar" }],
    ["В конце текста", "loop", { at_end: "loop" }],
  ])("список «%s» меняет только своё значение", (label, value, expected) => {
    show();
    fireEvent.change(screen.getByRole("combobox", { name: label }), { target: { value } });
    expect(onChange.mock.calls).toEqual([[expected]]);
  });

  it("длительность отсчёта и паузы видна только когда нужна", () => {
    show();
    expect(() => sliderOf("Отсчёт")).toThrow();
    expect(() => sliderOf("Пауза перед повтором")).toThrow();
    cleanup();
    show({ patch: { countdown_enabled: true, at_end: "loop" } });
    fireEvent.change(sliderOf("Отсчёт"), { target: { value: "10" } });
    fireEvent.change(sliderOf("Пауза перед повтором"), { target: { value: "0" } });
    expect(onChange.mock.calls).toEqual([[{ countdown_seconds: 10 }], [{ loop_delay: 0 }]]);
  });

  it("цвета и готовые положения строки чтения", () => {
    show();
    fireEvent.change(screen.getByLabelText("Цвет текста"), { target: { value: "#ff0000" } });
    fireEvent.click(screen.getByRole("button", { name: "Посередине" }));
    expect(onChange.mock.calls).toEqual([[{ text_color: "#ff0000" }], [{ reading_line: 50 }]]);
  });

  it("назначение клавиши: Esc отменяет, модификатор ждёт, повторный выбор другой строки переключает", () => {
    show();
    const binding = (action: string): HTMLElement =>
      screen.getByRole("button", { name: `Изменить клавишу: ${action}` });
    fireEvent.click(binding("Быстрее"));
    fireEvent.keyDown(window, { code: "Escape" });
    fireEvent.keyDown(window, { code: "KeyZ" });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.click(binding("Быстрее"));
    fireEvent.click(binding("Медленнее"));
    expect(binding("Быстрее").textContent).toBe("↓");
    fireEvent.keyDown(window, { code: "ControlLeft", ctrlKey: true });
    expect(binding("Медленнее").textContent).toBe("Нажмите…");
    fireEvent.keyDown(window, { code: "ArrowDown", ctrlKey: true });
    expect(onChange.mock.calls).toEqual([[{ keys: { ...TEST_SETTINGS.keys, slower: "Ctrl+ArrowDown" } }]]);
  });

  it("снятая клавиша показана прочерком", () => {
    show({ patch: { keys: { ...TEST_SETTINGS.keys, restart: "" } } });
    expect(screen.getByRole("button", { name: "Изменить клавишу: В начало" }).textContent).toBe("—");
  });

  it("выбор экрана и копий", () => {
    show({ screens: { displayId: 2, copies: [{ displayId: 1, mirror: false }] } });
    expect(screen.getByRole("option", { name: "Экран 2 · 1280×720" })).toBeTruthy();
    fireEvent.change(screen.getByRole("combobox", { name: "Показывать на" }), { target: { value: "1" } });
    fireEvent.click(screen.getByRole("checkbox", { name: "Отразить копию" }));
    fireEvent.click(screen.getByRole("checkbox", { name: /^Копия: Ноутбук/ }));
    expect(onScreens.mock.calls.map(([choice]) => choice)).toEqual([
      { displayId: 1, copies: [{ displayId: 1, mirror: false }] },
      { displayId: 2, copies: [{ displayId: 1, mirror: true }] },
      { displayId: 2, copies: [] },
    ]);
  });

  it("исчезнувший экран заменяется основным", () => {
    show({ screens: { displayId: 99, copies: [] } });
    expect((screen.getByRole("combobox", { name: "Показывать на" }) as HTMLSelectElement).value).toBe("1");
  });

  it("в браузере нет выбора экранов, но есть полный экран", () => {
    show({ desktop: false });
    expect(screen.queryByRole("combobox", { name: "Показывать на" })).toBeNull();
    expect(screen.getByRole("checkbox", { name: "Во весь экран" })).toBeTruthy();
  });
});
