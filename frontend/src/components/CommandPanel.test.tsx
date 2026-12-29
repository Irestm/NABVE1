import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CommandButtonDescriptor, CommandParamField, CommandResponse } from "../types";
import { CommandPanel } from "./CommandPanel";
import { QuickPanelContext } from "../quickPanel/context";
import type { QuickPanelState } from "../quickPanel/context";

vi.mock("./GestureModeControl", () => ({ GestureModeControl: () => <span>жесты-заглушка</span> }));
vi.mock("./DiscussionEndButton", () => ({ DiscussionEndButton: () => <span>дискуссия-заглушка</span> }));

interface RecordedRequest {
  url: string;
  body: unknown;
}

let requests: RecordedRequest[] = [];
let buttons: CommandButtonDescriptor[] = [];
let commandResponse: (name: string) => Response;
let listFails: boolean = false;

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function response(overrides: Partial<CommandResponse> = {}): CommandResponse {
  return { status: "executed", command: "x", message: "", token: null, result: null, explained: false, ...overrides };
}

function button(name: string, overrides: Partial<CommandButtonDescriptor> = {}): CommandButtonDescriptor {
  return {
    name,
    label: name,
    icon: "Power",
    dangerous: false,
    description: `описание ${name}`,
    group: "power",
    params_schema: null,
    ...overrides,
  };
}

function field(name: string, overrides: Partial<CommandParamField> = {}): CommandParamField {
  return { name, type: "text", label: name, min: null, max: null, options: null, optional: false, ...overrides };
}

function commandRequests(): RecordedRequest[] {
  return requests.filter((request) => request.url === "/api/command");
}

function dialogConfirm(): HTMLButtonElement {
  const dialog = screen.getByRole("alertdialog");
  const all = dialog.querySelectorAll<HTMLButtonElement>(".confirm-panel__confirm");
  const first = all[0];
  if (!first) {
    throw new Error("confirm button not found");
  }
  return first;
}

beforeEach(() => {
  requests = [];
  listFails = false;
  buttons = [];
  commandResponse = () => jsonResponse(response());
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
      requests.push({ url, body });
      if (url === "/api/commands/ui") {
        return listFails ? jsonResponse({}, 500) : jsonResponse(buttons);
      }
      if (url === "/api/command") {
        return commandResponse((body as { command: string }).command);
      }
      if (url === "/api/command/confirm") {
        return jsonResponse(response({ message: "подтверждено и выполнено" }));
      }
      return jsonResponse({}, 404);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("CommandPanel", () => {
  it("группирует кнопки в фиксированном порядке, неизвестные группы — в конце", async () => {
    buttons = [
      button("custom_one", { group: "misc", label: "Своя" }),
      button("mute", { group: "sound", label: "Без звука", icon: "VolumeX" }),
      button("shutdown", { group: "power", label: "Выключить" }),
      button("toggle_stopwatch", { group: "time_lang", label: "Секундомер-кнопка" }),
    ];
    const { container } = render(<CommandPanel />);
    await screen.findByText("Выключить");
    const labels = [...container.querySelectorAll(".command-panel__group-label")].map((node) => node.textContent);
    expect(labels).toEqual(["Питание и система", "Звук", "Время и язык", "misc"]);
    expect(screen.queryByText("Секундомер-кнопка")).toBeNull();
    expect(screen.getByRole("button", { name: "Секундомер" })).toBeTruthy();
  });

  it("группа режимов рендерит встроенные контролы", async () => {
    buttons = [button("discussion_start", { group: "modes", label: "Дискуссия" })];
    render(<CommandPanel />);
    expect(await screen.findByText("жесты-заглушка")).toBeTruthy();
    expect(screen.getByText("дискуссия-заглушка")).toBeTruthy();
  });

  it("ошибка загрузки списка", async () => {
    listFails = true;
    render(<CommandPanel />);
    expect(await screen.findByText("Не удалось загрузить список команд.")).toBeTruthy();
  });

  it("простая команда выполняется сразу и показывает результат", async () => {
    buttons = [button("lock_screen", { label: "Блокировка" })];
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("Блокировка"));
    expect(await screen.findByRole("status")).toHaveProperty("textContent", "Команда «Блокировка» выполнена.");
    expect(commandRequests()[0]?.body).toEqual({ command: "lock_screen", params: {} });
  });

  it("сообщение сервера важнее шаблонного; failed — как ошибка", async () => {
    buttons = [button("a", { label: "А" }), button("b", { label: "Б" })];
    commandResponse = (name: string) =>
      jsonResponse(name === "a" ? response({ message: "Готово!" }) : response({ status: "failed", message: "" }));
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("А"));
    expect((await screen.findByRole("status")).textContent).toBe("Готово!");
    fireEvent.click(screen.getByText("Б"));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("Не удалось выполнить «Б»."));
    expect(screen.getByRole("status").className).toContain("status-error");
  });

  it("сетевая ошибка — понятное сообщение", async () => {
    buttons = [button("a", { label: "А" })];
    commandResponse = () => jsonResponse({ detail: "down" }, 503);
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("А"));
    expect((await screen.findByRole("status")).textContent).toBe("Не удалось выполнить «А».");
  });

  it("confirmation_required от бэкенда подтверждается автоматически", async () => {
    buttons = [button("a", { label: "А" })];
    commandResponse = () => jsonResponse(response({ status: "confirmation_required", token: "tok" }));
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("А"));
    expect((await screen.findByRole("status")).textContent).toBe("подтверждено и выполнено");
    expect(requests.find((request) => request.url === "/api/command/confirm")?.body).toEqual({
      token: "tok",
      approved: true,
    });
  });

  it("ползунок громкости открывается на текущем уровне", async () => {
    const percent = field("percent", { type: "number", min: 0, max: 100 });
    buttons = [button("set_volume", { label: "Громкость", params_schema: [percent] })];
    commandResponse = () => jsonResponse(response({ result: { percent: 35 } }));
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("Громкость"));
    expect((await screen.findByRole<HTMLInputElement>("slider")).value).toBe("35");
    fireEvent.click(dialogConfirm());
    await waitFor(() =>
      expect(commandRequests().map((request) => request.body)).toEqual([
        { command: "get_volume", params: {} },
        { command: "set_volume", params: { percent: 35 } },
      ]),
    );
  });

  it("опасная команда сначала спрашивает подтверждение", async () => {
    buttons = [button("shutdown", { label: "Выключить", dangerous: true })];
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("Выключить"));
    expect(screen.getByRole("alertdialog", { name: "Вы уверены? — Выключить" })).toBeTruthy();
    expect(commandRequests()).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Отмена" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    fireEvent.click(screen.getByText("Выключить"));
    fireEvent.click(screen.getByRole("button", { name: "Да, выполнить" }));
    await waitFor(() => expect(commandRequests()).toHaveLength(1));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("форма параметров: значения по умолчанию, обязательные поля и приведение чисел", async () => {
    buttons = [
      button("create_folder", {
        label: "Папка",
        group: "files",
        params_schema: [
          field("name", { label: "Имя" }),
          field("where", { type: "select", label: "Где", options: ["desktop", "home"] }),
          field("level", { type: "number", label: "Уровень", min: 10, max: 90 }),
          field("count", { type: "number", label: "Сколько" }),
          field("note", { label: "Заметка", optional: true }),
        ],
      }),
    ];
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("Папка"));
    expect(screen.getByRole("alertdialog", { name: "Папка" })).toBeTruthy();
    expect((screen.getByLabelText("Где") as HTMLSelectElement).value).toBe("desktop");
    const slider = screen.getByLabelText(/^Уровень/) as HTMLInputElement;
    expect(slider.type).toBe("range");
    expect(slider.value).toBe("10");
    expect((screen.getByLabelText("Сколько") as HTMLInputElement).value).toBe("0");
    expect(dialogConfirm().disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Имя"), { target: { value: "Проекты" } });
    fireEvent.change(screen.getByLabelText("Где"), { target: { value: "home" } });
    fireEvent.change(slider, { target: { value: "50" } });
    expect(dialogConfirm().disabled).toBe(false);
    fireEvent.click(dialogConfirm());
    await waitFor(() => expect(commandRequests()).toHaveLength(1));
    expect(commandRequests()[0]?.body).toEqual({
      command: "create_folder",
      params: { name: "Проекты", where: "home", level: 50, count: 0 },
    });
  });

  it("таймер: по умолчанию 5 минут, пресеты и ч:м:с переводятся в минуты", async () => {
    buttons = [
      button("toggle_timer", {
        label: "Таймер",
        group: "time_lang",
        params_schema: [field("minutes", { type: "number", min: 1, max: 180, optional: true })],
      }),
    ];
    render(<CommandPanel />);
    fireEvent.click(await screen.findByText("Таймер"));
    fireEvent.click(screen.getByRole("button", { name: "Выполнить" }));
    await waitFor(() => expect(commandRequests()).toHaveLength(1));
    expect(commandRequests()[0]?.body).toEqual({ command: "toggle_timer", params: { minutes: 5 } });

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    fireEvent.click(screen.getByText("Таймер"));
    fireEvent.change(screen.getByLabelText("ч"), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText("мин"), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText("сек"), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "Выполнить" }));
    await waitFor(() => expect(commandRequests()).toHaveLength(2));
    expect(commandRequests()[1]?.body).toEqual({ command: "toggle_timer", params: { minutes: 90.5 } });

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    fireEvent.click(screen.getByText("Таймер"));
    fireEvent.click(screen.getByRole("button", { name: "15 мин" }));
    expect((screen.getByLabelText("мин") as HTMLInputElement).value).toBe("15");
    fireEvent.change(screen.getByLabelText("мин"), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Выполнить" }));
    await waitFor(() => expect(commandRequests()).toHaveLength(3));
    expect(commandRequests()[2]?.body).toEqual({ command: "toggle_timer", params: {} });
  });

  it("запуск настольной игры открывает текущую партию", async () => {
    const open = vi.fn();
    buttons = [
      button("start_board_game", {
        label: "Режим игры",
        group: "misc",
        params_schema: [field("game", { type: "select", options: ["Шахматы", "Шашки"] })],
      }),
    ];
    const panel: QuickPanelState = {
      pins: null,
      error: "",
      target: null,
      open,
      take: () => false,
      toggle: vi.fn(),
      move: vi.fn(),
      sync: vi.fn(),
    };
    render(
      <QuickPanelContext.Provider value={panel}>
        <CommandPanel />
      </QuickPanelContext.Provider>,
    );
    fireEvent.click(await screen.findByText("Режим игры"));
    fireEvent.click(screen.getByRole("button", { name: "Выполнить" }));
    await waitFor(() => expect(open).toHaveBeenCalledWith("game:current"));
    expect(commandRequests()[0]?.body).toEqual({ command: "start_board_game", params: { game: "Шахматы" } });
  });

  it("секундомер: старт, стоп, сброс", async () => {
    let now = 1_000_000;
    vi.spyOn(Date, "now").mockImplementation(() => now);
    buttons = [button("toggle_stopwatch", { group: "time_lang" })];
    const { container } = render(<CommandPanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Секундомер" }));
    const display = (): string => container.querySelector(".command-panel__stopwatch-display")?.textContent ?? "";
    expect(display()).toBe("00:00.00");
    expect((screen.getByRole("button", { name: "Сброс" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Старт" }));
    now += 65_430;
    fireEvent.click(screen.getByRole("button", { name: "Стоп" }));
    expect(display()).toBe("01:05.43");
    fireEvent.click(screen.getByRole("button", { name: "Старт" }));
    now += 3_600_000;
    fireEvent.click(screen.getByRole("button", { name: "Стоп" }));
    expect(display()).toBe("1:01:05.43");
    fireEvent.click(screen.getByRole("button", { name: "Сброс" }));
    expect(display()).toBe("00:00.00");
    act(() => {
      document.body.dispatchEvent(new Event("pointerdown", { bubbles: true }));
    });
    expect(container.querySelector(".command-panel__stopwatch")).toBeNull();
  });
});
