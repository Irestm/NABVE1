import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StoredPin } from "../api/quickPanel";
import { QuickPanelProvider } from "../quickPanel/QuickPanelProvider";
import type { CustomCommand } from "../types";
import { CustomCommandsPanel } from "./CustomCommandsPanel";

interface RecordedRequest {
  url: string;
  method: string;
  body: unknown;
}

let requests: RecordedRequest[] = [];
let facts: Record<string, string>;
let commands: CustomCommand[] = [];
let pins: StoredPin[] = [];
let failCommand: string | null = null;
let saveFails: boolean = false;
let deleteFails: boolean = false;

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function customCommand(id: string, overrides: Partial<CustomCommand> = {}): CustomCommand {
  return {
    id,
    trigger_phrase: `фраза ${id}`,
    action_type: "open_link",
    action_payload: { url: `https://example.com/${id}` },
    created_at: "2026-11-01T10:00:00",
    ...overrides,
  };
}

beforeEach(() => {
  requests = [];
  facts = { wake_phrase: "джарвис", tray_hide_phrase: "", custom_commands_require_confirmation: "1" };
  commands = [
    customCommand("c1"),
    customCommand("c2", { action_type: "play_audio", action_payload: { file_path: "C:\\Music\\song.mp3" } }),
    customCommand("c3", { action_type: "text_instruction", action_payload: { instruction: "скажи привет" } }),
  ];
  pins = [];
  failCommand = null;
  saveFails = false;
  deleteFails = false;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const rawBody = init?.body;
      const body: unknown = typeof rawBody === "string" ? JSON.parse(rawBody) : (rawBody ?? null);
      requests.push({ url, method, body });
      if (url === "/api/quick-panel/pins") {
        if (method === "PUT") {
          pins = body as StoredPin[];
        }
        return jsonResponse(pins);
      }
      if (url === "/api/command") {
        const { command, params } = body as { command: string; params: { key: string; value?: string } };
        if (command === failCommand) {
          return jsonResponse({ detail: "fail" }, 500);
        }
        if (command === "profile_get") {
          return jsonResponse({ status: "executed", result: { value: facts[params.key] ?? null } });
        }
        if (command === "profile_set") {
          facts[params.key] = params.value ?? "";
          return jsonResponse({ status: "executed", result: null });
        }
      }
      if (url === "/api/custom_commands" && method === "GET") {
        return jsonResponse({ commands });
      }
      if (url === "/api/custom_commands" && method === "POST") {
        if (saveFails) {
          return jsonResponse({}, 400);
        }
        const form = body as FormData;
        const created = customCommand(String(form.get("command_id") ?? "new"), {
          trigger_phrase: String(form.get("trigger_phrase")),
        });
        commands = [...commands.filter((item) => item.id !== created.id), created];
        return jsonResponse(created);
      }
      const deleteMatch = /^\/api\/custom_commands\/(.+)$/.exec(url);
      if (deleteMatch && method === "DELETE") {
        if (deleteFails) {
          return jsonResponse({}, 500);
        }
        commands = commands.filter((item) => item.id !== decodeURIComponent(deleteMatch[1] ?? ""));
        return jsonResponse({});
      }
      return jsonResponse({}, 404);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  delete window.assistantAPI;
});

function profileSets(): Array<{ key: string; value: string }> {
  return requests
    .filter((request) => request.url === "/api/command")
    .map((request) => request.body as { command: string; params: { key: string; value: string } })
    .filter((body) => body.command === "profile_set")
    .map((body) => body.params);
}

function wakeInput(): HTMLInputElement {
  return screen.getByPlaceholderText(/Добавляется к фразам по умолчанию/) as HTMLInputElement;
}

function wakeSave(): HTMLButtonElement {
  const row = wakeInput().parentElement;
  if (!row) {
    throw new Error("row not found");
  }
  return within(row).getByRole("button", { name: "Сохранить" }) as HTMLButtonElement;
}

async function renderLoaded(): Promise<void> {
  render(<CustomCommandsPanel />);
  await screen.findByText("фраза c1");
}

async function renderPinned(...ids: string[]): Promise<void> {
  pins = ids.map((id) => customPinOf(id));
  render(
    <QuickPanelProvider onNavigate={vi.fn()}>
      <CustomCommandsPanel />
    </QuickPanelProvider>,
  );
  await screen.findByRole("button", { name: /быстр.* доступ.*: фраза c1$/ });
}

function customPinOf(id: string, title: string = `фраза ${id}`): StoredPin {
  return { id: `custom:${id}`, title, icon: null };
}

function dialog(): HTMLElement {
  return screen.getByRole("alertdialog");
}

function dialogConfirm(): HTMLButtonElement {
  const button = dialog().querySelector<HTMLButtonElement>(".confirm-panel__confirm");
  if (!button) {
    throw new Error("confirm not found");
  }
  return button;
}

describe("CustomCommandsPanel", () => {
  it("загружает фразы, настройку подтверждения и список команд с превью", async () => {
    await renderLoaded();
    expect(wakeInput().value).toBe("джарвис");
    expect((screen.getByRole("checkbox") as HTMLInputElement).checked).toBe(true);
    expect(screen.getByText("Открыть ссылку — https://example.com/c1")).toBeTruthy();
    expect(screen.getByText("Воспроизвести аудио — song.mp3")).toBeTruthy();
    expect(screen.getByText("Текстовая инструкция — скажи привет")).toBeTruthy();
  });

  it("ошибка загрузки", async () => {
    failCommand = "profile_get";
    render(<CustomCommandsPanel />);
    expect(await screen.findByText("Не удалось загрузить настройки команд.")).toBeTruthy();
    expect(screen.queryByText("Загрузка…")).toBeNull();
  });

  it("пустой список команд", async () => {
    commands = [];
    render(<CustomCommandsPanel />);
    expect(await screen.findByText("Команд пока нет.")).toBeTruthy();
  });

  it("активационная фраза: проверка длины и сохранение в нижнем регистре", async () => {
    await renderLoaded();
    expect(wakeSave().disabled).toBe(true);
    fireEvent.change(wakeInput(), { target: { value: " эй " } });
    fireEvent.click(wakeSave());
    expect(await screen.findByText(/Активационная фраза слишком короткая/)).toBeTruthy();
    expect(profileSets()).toEqual([]);
    fireEvent.change(wakeInput(), { target: { value: "  Пятница " } });
    fireEvent.click(wakeSave());
    await waitFor(() => expect(profileSets()).toEqual([{ key: "wake_phrase", value: "пятница" }]));
    await waitFor(() => expect(wakeInput().value).toBe("пятница"));
    expect(wakeSave().disabled).toBe(true);
  });

  it("фразы трея сохраняются в свои ключи", async () => {
    await renderLoaded();
    const hide = screen.getByPlaceholderText(/Фраза скрытия/);
    const show = screen.getByPlaceholderText(/Фраза возврата/);
    fireEvent.change(hide, { target: { value: "Исчезни" } });
    fireEvent.click(within(hide.parentElement as HTMLElement).getByRole("button", { name: "Сохранить" }));
    fireEvent.change(show, { target: { value: "Вернись" } });
    fireEvent.click(within(show.parentElement as HTMLElement).getByRole("button", { name: "Сохранить" }));
    await waitFor(() =>
      expect(profileSets()).toEqual([
        { key: "tray_hide_phrase", value: "исчезни" },
        { key: "tray_show_phrase", value: "вернись" },
      ]),
    );
  });

  it("переключатель подтверждения сохраняет 0/1, ошибка показывается", async () => {
    await renderLoaded();
    const checkbox = screen.getByRole("checkbox") as HTMLInputElement;
    fireEvent.click(checkbox);
    await waitFor(() => expect(checkbox.checked).toBe(false));
    expect(profileSets()).toEqual([{ key: "custom_commands_require_confirmation", value: "0" }]);
    failCommand = "profile_set";
    fireEvent.click(checkbox);
    expect(await screen.findByText("Не удалось сохранить настройку подтверждения.")).toBeTruthy();
    expect(checkbox.checked).toBe(false);
  });

  it("создание команды-ссылки отправляет форму и обновляет список", async () => {
    await renderLoaded();
    fireEvent.click(screen.getByTitle("Добавить команду"));
    expect(screen.getByRole("alertdialog", { name: "Новая команда" })).toBeTruthy();
    expect(dialogConfirm().disabled).toBe(true);
    fireEvent.change(within(dialog()).getByLabelText("Фраза активации"), { target: { value: " открой почту " } });
    expect(dialogConfirm().disabled).toBe(true);
    fireEvent.change(within(dialog()).getByLabelText("Ссылка"), { target: { value: "https://mail.example" } });
    fireEvent.click(dialogConfirm());
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const post = requests.find((request) => request.url === "/api/custom_commands" && request.method === "POST");
    const form = post?.body as FormData;
    expect(form.get("trigger_phrase")).toBe("открой почту");
    expect(form.get("action_type")).toBe("open_link");
    expect(form.get("url")).toBe("https://mail.example");
    expect(form.has("command_id")).toBe(false);
    expect(await screen.findByText("открой почту")).toBeTruthy();
  });

  it("аудио-команда требует файл при создании", async () => {
    await renderLoaded();
    fireEvent.click(screen.getByTitle("Добавить команду"));
    fireEvent.change(within(dialog()).getByLabelText("Фраза активации"), { target: { value: "музыка" } });
    fireEvent.change(within(dialog()).getByLabelText("Тип действия"), { target: { value: "play_audio" } });
    expect(dialogConfirm().disabled).toBe(true);
    const file = new File(["x"], "beep.mp3", { type: "audio/mpeg" });
    fireEvent.change(within(dialog()).getByLabelText("Аудиофайл"), { target: { files: [file] } });
    expect(dialogConfirm().disabled).toBe(false);
    fireEvent.click(dialogConfirm());
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const form = requests.find((request) => request.method === "POST" && request.url === "/api/custom_commands")
      ?.body as FormData;
    expect((form.get("file") as File).name).toBe("beep.mp3");
    expect(form.has("url")).toBe(false);
  });

  it("редактирование: тип заблокирован, файл можно не менять, id уходит в форму", async () => {
    await renderLoaded();
    const card = screen.getByText("фраза c2").closest(".custom-commands-panel__card") as HTMLElement;
    fireEvent.click(within(card).getByTitle("Редактировать"));
    expect(screen.getByRole("alertdialog", { name: "Редактировать команду" })).toBeTruthy();
    expect((within(dialog()).getByLabelText("Тип действия") as HTMLSelectElement).disabled).toBe(true);
    expect(within(dialog()).getByText("Оставьте пустым, чтобы сохранить текущий файл.")).toBeTruthy();
    expect(dialogConfirm().disabled).toBe(false);
    fireEvent.click(dialogConfirm());
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const form = requests.find((request) => request.method === "POST" && request.url === "/api/custom_commands")
      ?.body as FormData;
    expect(form.get("command_id")).toBe("c2");
    expect(form.has("file")).toBe(false);
  });

  it("ошибка сохранения оставляет диалог открытым", async () => {
    saveFails = true;
    await renderLoaded();
    fireEvent.click(screen.getByTitle("Добавить команду"));
    fireEvent.change(within(dialog()).getByLabelText("Фраза активации"), { target: { value: "x" } });
    fireEvent.change(within(dialog()).getByLabelText("Ссылка"), { target: { value: "https://x" } });
    fireEvent.click(dialogConfirm());
    expect(await screen.findByText("Не удалось сохранить команду.")).toBeTruthy();
    expect(screen.getByRole("alertdialog")).toBeTruthy();
  });

  it("удаление команды и ошибка удаления", async () => {
    await renderLoaded();
    const card = screen.getByText("фраза c1").closest(".custom-commands-panel__card") as HTMLElement;
    fireEvent.click(within(card).getByTitle("Удалить"));
    await waitFor(() => expect(screen.queryByText("фраза c1")).toBeNull());
    deleteFails = true;
    const other = screen.getByText("фраза c3").closest(".custom-commands-panel__card") as HTMLElement;
    fireEvent.click(within(other).getByTitle("Удалить"));
    expect(await screen.findByText("Не удалось удалить команду.")).toBeTruthy();
    expect(screen.getByText("фраза c3")).toBeTruthy();
  });

  it("кнопка «Обзор…» есть только в Electron и подставляет путь", async () => {
    const pickExecutablePath = vi.fn(async () => "/usr/bin/steam");
    await renderLoaded();
    fireEvent.click(screen.getByTitle("Добавить команду"));
    fireEvent.change(within(dialog()).getByLabelText("Тип действия"), { target: { value: "launch_app" } });
    expect(within(dialog()).queryByRole("button", { name: "Обзор…" })).toBeNull();
    fireEvent.click(within(dialog()).getByRole("button", { name: "Отмена" }));
    window.assistantAPI = { backendBaseUrl: "", pickExecutablePath };
    fireEvent.click(screen.getByTitle("Добавить команду"));
    fireEvent.change(within(dialog()).getByLabelText("Тип действия"), { target: { value: "launch_app" } });
    fireEvent.click(within(dialog()).getByRole("button", { name: "Обзор…" }));
    await waitFor(() =>
      expect((within(dialog()).getByPlaceholderText("/usr/bin/...") as HTMLInputElement).value).toBe("/usr/bin/steam"),
    );
  });

  it("плюс на карточке закрепляет команду", async () => {
    await renderPinned();
    fireEvent.click(screen.getByRole("button", { name: "Закрепить в быстром доступе: фраза c1" }));
    await waitFor(() => expect(pins).toEqual([customPinOf("c1")]));
    expect(screen.getByRole("button", { name: "Убрать из быстрого доступа: фраза c1" })).toBeTruthy();
  });

  it("удалённая команда пропадает из закреплённых", async () => {
    await renderPinned("c1", "c2");
    fireEvent.click(screen.getAllByTitle("Удалить")[0] as HTMLElement);
    await waitFor(() => expect(pins).toEqual([customPinOf("c2")]));
  });

  it("переименованная команда обновляется в закреплённых", async () => {
    await renderPinned("c1", "c2");
    fireEvent.click(screen.getAllByTitle("Редактировать")[1] as HTMLElement);
    fireEvent.change(within(dialog()).getByLabelText("Фраза активации"), { target: { value: "музыка" } });
    fireEvent.click(dialogConfirm());
    await waitFor(() => expect(pins).toEqual([customPinOf("c1"), customPinOf("c2", "музыка")]));
  });
});
