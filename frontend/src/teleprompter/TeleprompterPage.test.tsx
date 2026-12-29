import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PrompterSettings, Script } from "../api/teleprompter";
import type { PrompterDesktopAPI, PrompterMessage } from "./desktop";
import { readPrompterParams } from "./PrompterWindow";
import { TeleprompterPage } from "./TeleprompterPage";

const SETTINGS: PrompterSettings = {
  font_family: "sans",
  font_size: 6,
  line_height: 1.35,
  letter_spacing: 0,
  word_spacing: 0,
  text_width: 80,
  text_color: "#ffffff",
  background_color: "#0c0c0c",
  background_opacity: 100,
  reading_line: 35,
  pointers: "both",
  pointer_color: "#4db1ff",
  focus_fade: true,
  mirror_horizontal: false,
  mirror_vertical: false,
  velocity: 3,
  base_speed: 1,
  curve: 1.2,
  countdown_enabled: true,
  countdown_seconds: 3,
  at_end: "stop",
  loop_delay: 3,
  show_timer: true,
  always_on_top: true,
  fullscreen: false,
  keys: {
    toggle: "Space",
    faster: "ArrowDown",
    slower: "ArrowUp",
    reverse: "KeyI",
    fast_forward: "KeyF",
    rewind: "KeyR",
    page_forward: "PageDown",
    page_back: "PageUp",
    next_marker: "Ctrl+PageDown",
    previous_marker: "Ctrl+PageUp",
    restart: "Home",
    fullscreen: "F11",
  },
};

interface Call {
  method: string;
  path: string;
  body: Record<string, unknown> | null;
}

let scripts: Script[] = [];
let calls: Call[] = [];

function respond({ method, path, body }: Call): unknown {
  if (path === "/settings") {
    return body ?? SETTINGS;
  }
  if (path === "/scripts" && method === "GET") {
    return scripts;
  }
  if (path === "/scripts") {
    const script = { id: 50, updated_at: "2026", ...body } as Script;
    scripts = [script, ...scripts];
    return script;
  }
  const id = Number(path.split("/")[2]);
  if (method === "DELETE") {
    scripts = scripts.filter((item) => item.id !== id);
    return { deleted: true };
  }
  return { ...scripts.find((item) => item.id === id), ...body };
}

beforeEach(() => {
  calls = [];
  scripts = [{ id: 1, title: "Речь", content: "<div>Добрый вечер, друзья</div>", updated_at: "2026" }];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const call: Call = {
        method: init?.method ?? "GET",
        path: String(input).replace("/api/teleprompter", ""),
        body: init?.body ? JSON.parse(String(init.body)) : null,
      };
      calls.push(call);
      return new Response(JSON.stringify(respond(call)), { status: 200 });
    }),
  );
});

afterEach(() => {
  cleanup();
  delete window.assistantAPI;
  vi.unstubAllGlobals();
});

function saved(method: string, path: string): Call[] {
  return calls.filter((call) => call.method === method && call.path === path);
}

describe("TeleprompterPage", () => {
  it("сохраняет правку текста", async () => {
    render(<TeleprompterPage />);
    const editor = await screen.findByRole("textbox", { name: "Текст для суфлёра" });
    await waitFor(() => expect(editor.textContent).toContain("Добрый вечер"));
    editor.innerHTML = "<div>Новое начало<script>x</script></div>";
    fireEvent.input(editor);
    await waitFor(() => expect(saved("PUT", "/scripts/1")).toHaveLength(1), { timeout: 2000 });
    expect(saved("PUT", "/scripts/1")[0]?.body).toEqual({ title: "Речь", content: "<div>Новое начало</div>" });
  });

  it("без текстов предлагает создать первый", async () => {
    scripts = [];
    render(<TeleprompterPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Новый текст" }));
    expect(await screen.findByRole("textbox", { name: "Название" })).toBeTruthy();
    expect((screen.getByRole("button", { name: "Начать показ" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("в браузере открывает суфлёр поверх страницы и слушает клавиши", async () => {
    render(<TeleprompterPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Начать показ" }));
    expect(await screen.findByRole("toolbar", { name: "Управление суфлёром" })).toBeTruthy();
    fireEvent.keyDown(window, { code: "Space", key: " " });
    expect(await screen.findByRole("timer")).toBeTruthy();
    fireEvent.keyDown(window, { code: "Digit7", key: "7" });
    await waitFor(() => expect(saved("PUT", "/settings").at(-1)?.body?.velocity).toBe(7));
    fireEvent.keyDown(window, { code: "Escape", key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("toolbar", { name: "Управление суфлёром" })).toBeNull());
  });

  it("новая клавиша снимается с прежнего действия", async () => {
    render(<TeleprompterPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Изменить клавишу: Обратный ход" }));
    fireEvent.keyDown(window, { code: "Space", key: " " });
    await waitFor(() => expect(saved("PUT", "/settings")).toHaveLength(1));
    expect(saved("PUT", "/settings")[0]?.body?.keys).toMatchObject({ reverse: "Space", toggle: "" });
  });

  it("в приложении открывает окно, показывает эфир и возвращается после закрытия", async () => {
    const listeners = new Set<(message: PrompterMessage) => void>();
    const teleprompter: PrompterDesktopAPI = {
      displays: async () => [
        { id: 11, label: "Ноутбук", width: 1920, height: 1080, primary: true },
        { id: 22, label: "Проектор", width: 1280, height: 720, primary: false },
      ],
      open: vi.fn(async () => true),
      close: vi.fn(),
      toggleFullscreen: vi.fn(),
      resize: vi.fn(),
      send: vi.fn(),
      onMessage: (callback) => {
        listeners.add(callback);
        return () => listeners.delete(callback);
      },
    };
    window.assistantAPI = { backendBaseUrl: "", teleprompter };
    render(<TeleprompterPage />);
    fireEvent.click(await screen.findByLabelText(/^Копия: Проектор/));
    fireEvent.click(screen.getByLabelText("Отразить копию"));
    fireEvent.click(screen.getByRole("button", { name: "Начать показ" }));
    expect(await screen.findByText("Идёт показ")).toBeTruthy();
    expect(teleprompter.open).toHaveBeenCalledWith({
      scriptId: 1,
      displayId: null,
      fullscreen: false,
      alwaysOnTop: true,
      copies: [{ displayId: 22, mirror: true }],
    });
    fireEvent.click(screen.getByRole("button", { name: "Завершить" }));
    expect(teleprompter.send).toHaveBeenCalledWith({ type: "command", command: "close" });
    listeners.forEach((listener) => listener({ type: "closed" }));
    await waitFor(() => expect(screen.queryByText("Идёт показ")).toBeNull());
  });
});

describe("readPrompterParams", () => {
  it("отличает окно суфлёра от приложения", () => {
    expect(readPrompterParams("?view=teleprompter&script=3&role=copy&mirror=1")).toEqual({
      scriptId: 3,
      copy: true,
      mirror: true,
    });
    expect(readPrompterParams("?view=teleprompter&script=x")).toBeNull();
    expect(readPrompterParams("")).toBeNull();
  });
});
