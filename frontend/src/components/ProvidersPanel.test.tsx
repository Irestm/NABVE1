import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProviderHealth, ProviderInfo, ProvidersOverview } from "../api/providers";
import { ProvidersPanel } from "./ProvidersPanel";

interface RecordedRequest {
  url: string;
  method: string;
  body: unknown;
}

let requests: RecordedRequest[] = [];
let overview: ProvidersOverview;
let health: ProviderHealth[];
let overviewFails: boolean = false;
let healthFails: boolean = false;
let keyError: string | null = null;
let configError: string | null = null;

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function provider(name: string, overrides: Partial<ProviderInfo> = {}): ProviderInfo {
  return { name, enabled: true, experimental: false, needs_key: true, key_configured: false, model: null, ...overrides };
}

function healthOf(name: string, overrides: Partial<ProviderHealth> = {}): ProviderHealth {
  return { name, status: "ok", detail: null, latency_ms: null, experimental: false, extra: {}, ...overrides };
}

function baseOverview(): ProvidersOverview {
  return {
    claude_connection: "api_key",
    subscription_available: true,
    chains: { default: ["ollama", "gemini_api", "anthropic_api"], complex: ["anthropic_api"] },
    providers: [
      provider("ollama", { needs_key: false, model: "qwen2.5:7b" }),
      provider("anthropic_api", { key_configured: true }),
      provider("anthropic_subscription", { needs_key: false }),
      provider("gemini_api", { enabled: false }),
      provider("browser_chain", { needs_key: false, experimental: true }),
    ],
    experimental_warning: "Экспериментально: может нарушать правила сервисов.",
  };
}

beforeEach(() => {
  requests = [];
  overview = baseOverview();
  health = [
    healthOf("ollama", { latency_ms: 120 }),
    healthOf("anthropic_api", { status: "auth_error", detail: "401 invalid x-api-key" }),
    healthOf("gemini_api", { status: "disabled" }),
  ];
  overviewFails = false;
  healthFails = false;
  keyError = null;
  configError = null;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
      requests.push({ url, method, body });
      if (url === "/api/providers") {
        return overviewFails ? jsonResponse({}, 500) : jsonResponse(overview);
      }
      if (url === "/api/providers/health") {
        return healthFails ? jsonResponse({}, 500) : jsonResponse(health);
      }
      if (url === "/api/providers/config") {
        if (configError) {
          return jsonResponse({ detail: configError }, 500);
        }
        const update = body as Partial<ProvidersOverview> & { enabled?: Record<string, boolean> };
        if (update.claude_connection) {
          overview = { ...overview, claude_connection: update.claude_connection };
        }
        if (update.chains) {
          overview = { ...overview, chains: { ...overview.chains, ...update.chains } };
        }
        if (update.enabled) {
          const enabled = update.enabled;
          overview = {
            ...overview,
            providers: overview.providers.map((item) =>
              item.name in enabled ? { ...item, enabled: Boolean(enabled[item.name]) } : item,
            ),
          };
        }
        return jsonResponse(overview);
      }
      const keyMatch = /^\/api\/providers\/([^/]+)\/key$/.exec(url);
      if (keyMatch) {
        if (keyError) {
          return jsonResponse({ detail: keyError }, 400);
        }
        const name = keyMatch[1];
        overview = {
          ...overview,
          providers: overview.providers.map((item) =>
            item.name === name ? { ...item, key_configured: method === "POST" } : item,
          ),
        };
        return jsonResponse(overview);
      }
      return jsonResponse({}, 404);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function row(title: string): HTMLElement {
  const name = screen.getByText(title, { selector: ".providers__name" });
  const item = name.closest("li");
  if (!item) {
    throw new Error(`row ${title} not found`);
  }
  return item;
}

function healthRequests(): number {
  return requests.filter((request) => request.url === "/api/providers/health").length;
}

async function renderLoaded(): Promise<void> {
  render(<ProvidersPanel />);
  await screen.findByText("Локальная модель (Ollama)", { selector: ".providers__name" });
  await waitFor(() => expect(screen.queryByText("проверка…")).toBeNull());
}

describe("ProvidersPanel", () => {
  it("загрузка и ошибка загрузки", async () => {
    overviewFails = true;
    render(<ProvidersPanel />);
    expect(screen.getByText("Загрузка…")).toBeTruthy();
    expect(await screen.findByText("Не удалось загрузить список провайдеров.")).toBeTruthy();
  });

  it("показывает провайдеров, модели, статусы и предупреждение экспериментальных", async () => {
    await renderLoaded();
    expect(within(row("Локальная модель (Ollama)")).getByText("qwen2.5:7b")).toBeTruthy();
    expect(within(row("Локальная модель (Ollama)")).getByText("работает · 120 мс")).toBeTruthy();
    expect(within(row("Gemini API")).getByText("выключен")).toBeTruthy();
    expect(within(row("ИИ через браузер")).getByText("Экспериментально: может нарушать правила сервисов.")).toBeTruthy();
    expect(within(row("ИИ через браузер")).getByText("—")).toBeTruthy();
    expect(screen.queryByText("anthropic_subscription", { selector: ".providers__name" })).toBeNull();
    const claude = screen.getByRole("region", { name: "Claude" });
    const badge = within(claude).getAllByText("ключ отклонён")[0];
    expect(badge?.getAttribute("title")).toBe("401 invalid x-api-key");
  });

  it("ошибка проверки здоровья", async () => {
    healthFails = true;
    render(<ProvidersPanel />);
    expect(await screen.findByText("Не удалось проверить провайдеров.")).toBeTruthy();
  });

  it("переключает способ подключения Claude", async () => {
    await renderLoaded();
    const subscription = screen.getByRole("radio", { name: "Подписка (через свой Claude CLI)" });
    expect(subscription.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(subscription);
    await waitFor(() => expect(subscription.getAttribute("aria-checked")).toBe("true"));
    expect(requests.find((request) => request.url === "/api/providers/config")?.body).toEqual({
      claude_connection: "subscription",
    });
    expect(screen.getByText(/curl -fsSL https:\/\/claude.ai\/install.sh/)).toBeTruthy();
    expect(screen.queryByText("Claude — API-ключ", { selector: ".providers__name" })).toBeNull();
  });

  it("подписка недоступна в сборке — кнопка заблокирована", async () => {
    overview = { ...baseOverview(), subscription_available: false };
    await renderLoaded();
    expect((screen.getByRole("radio", { name: /Подписка/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText("Подключение через подписку недоступно в этой сборке.")).toBeTruthy();
  });

  it("включение провайдера сохраняет и перепроверяет здоровье", async () => {
    await renderLoaded();
    const before = healthRequests();
    const toggle = within(row("Gemini API")).getByRole("checkbox") as HTMLInputElement;
    expect(toggle.checked).toBe(false);
    fireEvent.click(toggle);
    await waitFor(() => expect(toggle.checked).toBe(true));
    expect(requests.find((request) => request.url === "/api/providers/config")?.body).toEqual({
      enabled: { gemini_api: true },
    });
    await waitFor(() => expect(healthRequests()).toBe(before + 1));
  });

  it("сохраняет ключ провайдера", async () => {
    await renderLoaded();
    const gemini = row("Gemini API");
    expect(within(gemini).getByText("Ключ не задан — провайдер пропускается в цепочке.")).toBeTruthy();
    fireEvent.change(within(gemini).getByPlaceholderText("Вставьте свой API-ключ"), { target: { value: "AIza-1" } });
    fireEvent.click(within(gemini).getByRole("button", { name: "Сохранить" }));
    expect(await within(gemini).findByText("Ключ сохранён в системном хранилище секретов.")).toBeTruthy();
    expect(requests.find((request) => request.url === "/api/providers/gemini_api/key")?.body).toEqual({
      api_key: "AIza-1",
    });
  });

  it("отклонённый ключ показывает detail в поле и в панели", async () => {
    keyError = "Ключ не прошёл проверку";
    await renderLoaded();
    const gemini = row("Gemini API");
    fireEvent.change(within(gemini).getByPlaceholderText("Вставьте свой API-ключ"), { target: { value: "bad" } });
    fireEvent.click(within(gemini).getByRole("button", { name: "Сохранить" }));
    await waitFor(() => expect(screen.getAllByText("Ключ не прошёл проверку")).toHaveLength(2));
  });

  it("удаляет ключ Claude", async () => {
    await renderLoaded();
    const claudeRow = row("Claude — API-ключ");
    fireEvent.click(within(claudeRow).getByRole("button", { name: "Удалить" }));
    await waitFor(() => expect(within(claudeRow).queryByRole("button", { name: "Удалить" })).toBeNull());
    expect(requests.find((request) => request.url === "/api/providers/anthropic_api/key")?.method).toBe("DELETE");
  });

  it("меняет порядок цепочки и помечает неактивных", async () => {
    const { container } = render(<ProvidersPanel />);
    await screen.findByText("Локальная модель (Ollama)", { selector: ".providers__name" });
    const chain = container.querySelector(".providers__chain-list");
    if (!(chain instanceof HTMLElement)) {
      throw new Error("chain not found");
    }
    const names = (): string[] =>
      [...chain.querySelectorAll(".providers__chain-name")].map((node) => node.textContent ?? "");
    expect(names()).toEqual(["Локальная модель (Ollama)", "Gemini API", "Claude — API-ключ"]);
    expect(chain.querySelectorAll(".providers__chain-item--inactive")).toHaveLength(1);
    expect((within(chain).getByRole("button", { name: "Поднять «Локальная модель (Ollama)» выше" }) as HTMLButtonElement).disabled).toBe(true);
    expect((within(chain).getByRole("button", { name: "Опустить «Claude — API-ключ» ниже" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(within(chain).getByRole("button", { name: "Поднять «Claude — API-ключ» выше" }));
    await waitFor(() => expect(names()).toEqual(["Локальная модель (Ollama)", "Claude — API-ключ", "Gemini API"]));
    expect(requests.find((request) => request.url === "/api/providers/config")?.body).toEqual({
      chains: { default: ["ollama", "anthropic_api", "gemini_api"] },
    });
  });

  it("ошибка сохранения переключения показывается без необработанного отказа", async () => {
    configError = "Конфиг не сохранён";
    await renderLoaded();
    const toggle = within(row("Gemini API")).getByRole("checkbox") as HTMLInputElement;
    fireEvent.click(toggle);
    expect(await screen.findByText("Конфиг не сохранён")).toBeTruthy();
    await waitFor(() => expect(toggle.disabled).toBe(false));
    expect(toggle.checked).toBe(false);
  });

  it("ошибка сохранения порядка цепочки показывается без необработанного отказа", async () => {
    configError = "Цепочка не сохранена";
    const { container } = render(<ProvidersPanel />);
    await screen.findByText("Локальная модель (Ollama)", { selector: ".providers__name" });
    const chain = container.querySelector(".providers__chain-list");
    if (!(chain instanceof HTMLElement)) {
      throw new Error("chain not found");
    }
    const up = within(chain).getByRole("button", { name: "Поднять «Claude — API-ключ» выше" }) as HTMLButtonElement;
    fireEvent.click(up);
    expect(await screen.findByText("Цепочка не сохранена")).toBeTruthy();
    await waitFor(() => expect(up.disabled).toBe(false));
    const names = [...chain.querySelectorAll(".providers__chain-name")].map((node) => node.textContent ?? "");
    expect(names).toEqual(["Локальная модель (Ollama)", "Gemini API", "Claude — API-ключ"]);
  });

  it("кнопка «Проверить» перезапрашивает статусы", async () => {
    await renderLoaded();
    const before = healthRequests();
    fireEvent.click(screen.getByRole("button", { name: "Проверить" }));
    await waitFor(() => expect(healthRequests()).toBe(before + 1));
  });
});
