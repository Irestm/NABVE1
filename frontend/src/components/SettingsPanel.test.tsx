import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StoredPin } from "../api/quickPanel";
import type { DesignDefinition } from "../design/types";
import { QuickPanel } from "../quickPanel/QuickPanel";
import { QuickPanelProvider } from "../quickPanel/QuickPanelProvider";
import { SettingsPanel } from "./SettingsPanel";

vi.mock("../design/registry", async () => {
  const { phrase } = await import("../i18n");
  const designs: DesignDefinition[] = [
    { id: "saas", name: phrase("Студия"), tagline: phrase("Базовое ядро в строгом интерфейсе"), description: phrase("Студия"), Component: () => <span>orb-saas</span> },
    { id: "sun", name: phrase("Живое Солнце"), tagline: phrase("Тёплое солнце с живыми лучами"), description: phrase("Живое Солнце"), Component: () => <span>orb-sun</span> },
  ];
  return { DESIGNS: designs };
});
vi.mock("./CustomCommandsPanel", () => ({ CustomCommandsPanel: () => <div>custom-commands-stub</div> }));
vi.mock("./BackupsPanel", () => ({ BackupsPanel: () => <div>backups-stub</div> }));
vi.mock("./DiagnosticsPanel", () => ({ DiagnosticsPanel: () => <div>diagnostics-stub</div> }));
vi.mock("./PersonalityPanel", () => ({ PersonalityPanel: () => <div>personality-stub</div> }));
vi.mock("./PowerSettingsPanel", () => ({ PowerSettingsPanel: () => <div>power-stub</div> }));
vi.mock("./VoiceSettingsPanel", () => ({ VoiceSettingsPanel: () => <div>voice-stub</div> }));

interface CommandCall {
  command: string;
  params: Record<string, unknown>;
}

let commandCalls: CommandCall[] = [];
let facts: Record<string, string>;
let failCommands: Set<string>;
let claudeStatuses: Array<Record<string, unknown>>;
let extractedKeys: string[] = [];
let pins: StoredPin[] = [];

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function executed(result: Record<string, unknown> | null): Response {
  return jsonResponse({ status: "executed", command: "x", message: "", token: null, result });
}

beforeEach(() => {
  commandCalls = [];
  facts = { assistant_name: "Джарвис", about_me: "", gender: "female", stop_word: "стоп" };
  failCommands = new Set<string>();
  claudeStatuses = [{ loggedIn: false, error: "not logged in" }];
  extractedKeys = [];
  pins = [{ id: "settings:voice", title: "Голос", icon: null }];
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/quick-panel/pins") {
        if (init?.method === "PUT") {
          pins = JSON.parse(String(init.body)) as StoredPin[];
        }
        return jsonResponse(pins);
      }
      if (String(input) !== "/api/command") {
        return jsonResponse({}, 404);
      }
      const call = JSON.parse(String(init?.body)) as CommandCall;
      commandCalls.push(call);
      if (failCommands.has(call.command)) {
        return jsonResponse({ detail: "fail" }, 500);
      }
      switch (call.command) {
        case "profile_get":
          return executed({ value: facts[String(call.params.key)] ?? null });
        case "profile_set":
          facts[String(call.params.key)] = String(call.params.value);
          return executed(null);
        case "profile_save_about_me":
          return executed({ extracted_keys: extractedKeys });
        case "claude_cli_status":
          return executed(claudeStatuses.length > 1 ? (claudeStatuses.shift() ?? {}) : (claudeStatuses[0] ?? {}));
        case "claude_cli_login":
          return executed(null);
        default:
          return jsonResponse({}, 404);
      }
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function openPanel(onDesignChange: (id: string) => void = vi.fn()): void {
  render(<SettingsPanel designId="saas" onDesignChange={onDesignChange} />);
  fireEvent.click(screen.getByRole("button", { name: "Настройки ассистента" }));
}

async function openPinnedVoiceTab(): Promise<void> {
  render(
    <QuickPanelProvider onNavigate={vi.fn()}>
      <QuickPanel />
      <SettingsPanel designId="saas" onDesignChange={vi.fn()} />
    </QuickPanelProvider>,
  );
  fireEvent.click(await screen.findByRole("button", { name: "Голос · настройки" }));
  await screen.findByRole("dialog", { name: "Настройки" });
}

function settingsDialog(): HTMLElement {
  return screen.getByRole("dialog", { name: "Настройки" });
}

function tab(name: string): void {
  fireEvent.click(within(settingsDialog()).getByRole("button", { name }));
}

function profileSets(): Array<Record<string, unknown>> {
  return commandCalls.filter((call) => call.command === "profile_set").map((call) => call.params);
}

describe("SettingsPanel", () => {
  it("открывается в портале и закрывается крестиком и фоном", () => {
    const { container } = render(<SettingsPanel designId="saas" onDesignChange={vi.fn()} />);
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Настройки ассистента" }));
    expect(container.contains(settingsDialog())).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Закрыть настройки" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Настройки ассистента" }));
    const backdrop = document.querySelector(".settings-overlay__backdrop");
    if (!backdrop) {
      throw new Error("backdrop not found");
    }
    fireEvent.click(backdrop);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("вкладка дизайна: выделяет текущий и меняет по клику и клавиатуре", () => {
    const onDesignChange = vi.fn();
    openPanel(onDesignChange);
    const cards = within(settingsDialog()).getAllByRole("button", { name: /Базовое ядро в строгом интерфейсе|Тёплое солнце/ });
    expect(cards.map((card) => card.className.includes("design-card--active"))).toEqual([true, false]);
    fireEvent.click(within(settingsDialog()).getByText("Живое Солнце"));
    fireEvent.keyDown(cards[0] as HTMLElement, { key: "Enter" });
    fireEvent.keyDown(cards[1] as HTMLElement, { key: " " });
    fireEvent.keyDown(cards[1] as HTMLElement, { key: "a" });
    expect(onDesignChange.mock.calls).toEqual([["sun"], ["saas"], ["sun"]]);
  });

  it("вкладка дизайна: переключает светлую и тёмную тему", () => {
    const onColorSchemeChange = vi.fn();
    render(
      <SettingsPanel
        designId="saas"
        onDesignChange={vi.fn()}
        colorScheme="system"
        onColorSchemeChange={onColorSchemeChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Настройки ассистента" }));
    const options = within(settingsDialog()).getAllByRole("radio");
    expect(options.map((option) => option.getAttribute("aria-checked"))).toEqual(["true", "false", "false"]);
    fireEvent.click(within(settingsDialog()).getByRole("radio", { name: "Светлая" }));
    fireEvent.click(within(settingsDialog()).getByRole("radio", { name: "Тёмная" }));
    expect(onColorSchemeChange.mock.calls).toEqual([["light"], ["dark"]]);
  });

  it("профиль загружается один раз при первом открытии", async () => {
    openPanel();
    tab("Профиль");
    await waitFor(() => expect((screen.getByPlaceholderText("Как называть себя") as HTMLInputElement).value).toBe("Джарвис"));
    expect((screen.getByLabelText("Мэм (женский)") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByPlaceholderText("Например: стоп") as HTMLInputElement).value).toBe("стоп");
    expect(screen.getByText("custom-commands-stub")).toBeTruthy();
    const loads = commandCalls.filter((call) => call.command === "profile_get").length;
    expect(loads).toBe(4);
    fireEvent.click(screen.getByRole("button", { name: "Закрыть настройки" }));
    fireEvent.click(screen.getByRole("button", { name: "Настройки ассистента" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(commandCalls.filter((call) => call.command === "profile_get").length).toBe(loads);
  });

  it("ошибка загрузки профиля", async () => {
    failCommands.add("profile_get");
    openPanel();
    tab("Профиль");
    expect(await screen.findByText("Не удалось загрузить настройки профиля.")).toBeTruthy();
  });

  it("сохраняет имя, стоп-слово (в нижнем регистре) и обращение", async () => {
    openPanel();
    tab("Профиль");
    const name = screen.getByPlaceholderText("Как называть себя") as HTMLInputElement;
    await waitFor(() => expect(name.value).toBe("Джарвис"));
    const nameSave = within(name.parentElement as HTMLElement).getByRole("button", { name: "Сохранить" }) as HTMLButtonElement;
    expect(nameSave.disabled).toBe(true);
    fireEvent.change(name, { target: { value: " Пятница " } });
    fireEvent.click(nameSave);
    expect(await screen.findByText("Сохранено.")).toBeTruthy();

    const stopWord = screen.getByPlaceholderText("Например: стоп");
    fireEvent.change(stopWord, { target: { value: "ХВАТИТ" } });
    fireEvent.click(within(stopWord.parentElement as HTMLElement).getByRole("button", { name: "Сохранить" }));
    await waitFor(() => expect((stopWord as HTMLInputElement).value).toBe("хватит"));

    fireEvent.click(screen.getByLabelText("Сэр (мужской)"));
    await waitFor(() => expect((screen.getByLabelText("Сэр (мужской)") as HTMLInputElement).checked).toBe(true));

    expect(profileSets()).toEqual([
      { key: "assistant_name", value: "Пятница" },
      { key: "stop_word", value: "хватит" },
      { key: "gender", value: "male" },
    ]);
  });

  it("ошибки сохранения показываются рядом с полем", async () => {
    openPanel();
    tab("Профиль");
    const name = screen.getByPlaceholderText("Как называть себя") as HTMLInputElement;
    await waitFor(() => expect(name.value).toBe("Джарвис"));
    failCommands.add("profile_set");
    fireEvent.change(name, { target: { value: "Вика" } });
    fireEvent.click(within(name.parentElement as HTMLElement).getByRole("button", { name: "Сохранить" }));
    expect(await screen.findByText("Не удалось сохранить имя.")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Сэр (мужской)"));
    expect(await screen.findByText("Не удалось сохранить обращение.")).toBeTruthy();
    expect((screen.getByLabelText("Мэм (женский)") as HTMLInputElement).checked).toBe(true);
  });

  it("«О себе» сообщает, сколько фактов выделено", async () => {
    extractedKeys = ["city", "job"];
    openPanel();
    tab("Профиль");
    const about = screen.getByPlaceholderText("Расскажи о себе — ассистент запомнит это");
    await waitFor(() => expect(commandCalls.filter((call) => call.command === "profile_get")).toHaveLength(4));
    fireEvent.change(about, { target: { value: "Живу в Киеве, работаю программистом" } });
    fireEvent.click(screen.getByRole("button", { name: "Запомнить" }));
    expect(await screen.findByText("Запомнил (выделил 2 факт(а/ов): city, job).")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Запомнить" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("переключает вложенные панели", () => {
    openPanel();
    tab("Голос");
    expect(screen.getByText("voice-stub")).toBeTruthy();
    tab("Личность");
    expect(screen.getByText("personality-stub")).toBeTruthy();
    tab("Питание");
    expect(screen.getByText("power-stub")).toBeTruthy();
    tab("Диагностика");
    expect(screen.getByText("diagnostics-stub")).toBeTruthy();
    expect(screen.getByText("backups-stub")).toBeTruthy();
  });

  it("генерация кода: подключённый Claude", async () => {
    claudeStatuses = [{ loggedIn: true, email: "me@example.com" }];
    openPanel();
    tab("Генерация кода");
    expect(await screen.findByText("Claude подключён (me@example.com)")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Войти в Claude" })).toBeNull();
  });

  it("генерация кода: ошибка проверки статуса", async () => {
    failCommands.add("claude_cli_status");
    openPanel();
    tab("Генерация кода");
    expect(
      await screen.findByText("Claude не подключён — генерация кода недоступна (Не удалось проверить статус.)"),
    ).toBeTruthy();
  });

  it("вход в Claude опрашивает статус, пока не войдёт", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    claudeStatuses = [{ loggedIn: false, error: "not logged in" }, { loggedIn: false }, { loggedIn: true, email: "a@b.c" }];
    openPanel();
    tab("Генерация кода");
    const login = await screen.findByRole("button", { name: "Войти в Claude" });
    fireEvent.click(login);
    expect(await screen.findByRole("button", { name: "Ожидаю вход в браузере…" })).toBeTruthy();
    expect(commandCalls.some((call) => call.command === "claude_cli_login")).toBe(true);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(await screen.findByText("Claude подключён (a@b.c)")).toBeTruthy();
    expect(commandCalls.filter((call) => call.command === "claude_cli_status")).toHaveLength(3);
  });

  it("закреплённая вкладка открывает окно сразу на ней", async () => {
    await openPinnedVoiceTab();
    expect(within(settingsDialog()).getByText("voice-stub")).toBeTruthy();
    expect(within(settingsDialog()).getByRole("button", { name: "Голос" }).className).toContain("settings-panel__tab--active");
  });

  it("плюс в шапке закрепляет текущую вкладку", async () => {
    await openPinnedVoiceTab();
    tab("Питание");
    fireEvent.click(
      within(settingsDialog()).getByRole("button", { name: "Закрепить в быстром доступе: Питание · настройки" }),
    );
    await waitFor(() => expect(pins.map((pin) => pin.id)).toEqual(["settings:voice", "settings:power"]));
    expect(
      within(settingsDialog()).getByRole("button", { name: "Убрать из быстрого доступа: Питание · настройки" }),
    ).toBeTruthy();
  });
});
