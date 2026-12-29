import { vi } from "vitest";
import type { PrompterSettings, Script } from "../api/teleprompter";
import type { PrompterDesktopAPI, PrompterMessage } from "./desktop";

export const TEST_SETTINGS: PrompterSettings = {
  font_family: "sans",
  font_size: 5,
  line_height: 1,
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
  curve: 1,
  countdown_enabled: false,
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

export interface ServerCall {
  method: string;
  path: string;
  body: Record<string, unknown> | null;
}

export type Answer = Response | Promise<Response> | undefined;

export function testScript(id: number, title: string, content: string): Script {
  return { id, title, content, updated_at: "2026" };
}

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

export function stubTeleprompterServer(scripts: Script[], override: (call: ServerCall) => Answer = () => undefined): ServerCall[] {
  const calls: ServerCall[] = [];
  let stored = scripts;

  function respond({ method, path, body }: ServerCall): Response {
    if (path === "/settings") {
      return json(body ?? TEST_SETTINGS);
    }
    if (path === "/scripts" && method === "GET") {
      return json(stored);
    }
    if (path === "/scripts") {
      const created: Script = { ...testScript(50, "", ""), ...body };
      stored = [created, ...stored];
      return json(created);
    }
    const id = Number(path.split("/")[2]);
    const found = stored.find((item) => item.id === id);
    if (!found) {
      return json({ detail: "нет такого" }, 404);
    }
    if (method === "DELETE") {
      stored = stored.filter((item) => item.id !== id);
      return json({ deleted: true });
    }
    const updated: Script = { ...found, ...body };
    stored = stored.map((item) => (item.id === id ? updated : item));
    return json(updated);
  }

  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const call: ServerCall = {
        method: init?.method ?? "GET",
        path: String(input).replace("/api/teleprompter", ""),
        body: typeof init?.body === "string" ? (JSON.parse(init.body) as Record<string, unknown>) : null,
      };
      calls.push(call);
      return (await override(call)) ?? respond(call);
    }),
  );
  return calls;
}

export interface TestDesktop {
  api: PrompterDesktopAPI;
  emit: (message: PrompterMessage) => void;
  listenerCount: () => number;
}

export function installDesktop(): TestDesktop {
  const listeners = new Set<(message: PrompterMessage) => void>();
  const api: PrompterDesktopAPI = {
    displays: vi.fn(async () => []),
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
  window.assistantAPI = { backendBaseUrl: "", teleprompter: api };
  return {
    api,
    emit: (message) => [...listeners].forEach((listener) => listener(message)),
    listenerCount: () => listeners.size,
  };
}

export function stubTextLayout(height: number, offsets: Record<string, number> = {}): void {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(height);
  vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockImplementation(function offsetTop(this: HTMLElement): number {
    return offsets[this.dataset.marker ?? ""] ?? 0;
  });
  HTMLElement.prototype.setPointerCapture = vi.fn();
  Object.assign(document.defaultView ?? window, { PointerEvent: MouseEvent });
}

export function fakeFrames(): void {
  vi.useFakeTimers({
    toFake: ["setTimeout", "clearTimeout", "setInterval", "clearInterval", "requestAnimationFrame", "cancelAnimationFrame", "performance"],
  });
}

export function sliderOf(label: string): HTMLInputElement {
  const holder = [...document.querySelectorAll(".tp-slider")].find((item) => item.querySelector("span")?.textContent === label);
  const input = holder?.querySelector("input");
  if (!input) {
    throw new Error(`Нет ползунка «${label}»`);
  }
  return input;
}
