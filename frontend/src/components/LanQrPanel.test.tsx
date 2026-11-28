import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LanAccessState } from "../api/network";

vi.mock("../platform/electronAdapter", () => ({ isElectron: (): boolean => true }));
vi.mock("qrcode", () => ({ default: { toDataURL: vi.fn(async (): Promise<string> => "data:image/png;base64,QR") } }));

import { LanQrPanel } from "./LanQrPanel";

interface RecordedRequest {
  url: string;
  method: string;
  body: unknown;
}

let requests: RecordedRequest[] = [];
let state: LanAccessState;
let lanUrlStatus = 200;

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

beforeEach(() => {
  requests = [];
  lanUrlStatus = 200;
  state = { enabled: false, active: false, restart_required: false, env_override: false };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const body: unknown = init?.body ? JSON.parse(String(init.body)) : undefined;
      requests.push({ url, method, body });
      if (url.includes("/api/network/lan") && method === "PUT") {
        const enabled = (body as { enabled: boolean }).enabled;
        state = { ...state, enabled, restart_required: enabled !== state.active };
        return jsonResponse(state);
      }
      if (url.includes("/api/network/lan")) {
        return jsonResponse(state);
      }
      if (url.includes("/api/lan_url")) {
        return jsonResponse({ url: "http://192.168.1.5:8756/?token=t" }, lanUrlStatus);
      }
      return jsonResponse({ detail: "unexpected" }, 404);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("LanQrPanel", () => {
  it("по умолчанию доступ выключен и QR-код не запрашивается", async () => {
    render(<LanQrPanel />);

    const toggle = await screen.findByRole("checkbox");
    expect((toggle as HTMLInputElement).checked).toBe(false);
    expect(screen.getByText("Ассистент доступен только на этом компьютере.")).toBeTruthy();
    expect(requests.some((request) => request.url.includes("/api/lan_url"))).toBe(false);
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("включение сохраняет настройку и просит перезапуск", async () => {
    render(<LanQrPanel />);

    fireEvent.click(await screen.findByRole("checkbox"));

    await screen.findByText("Перезапустите приложение, чтобы изменение вступило в силу.");
    expect(requests).toContainEqual(expect.objectContaining({ method: "PUT", body: { enabled: true } }));
    expect(screen.getByText("Включайте только в доверенной сети: соединение не шифруется.")).toBeTruthy();
  });

  it("при активном доступе показывает QR-код и адрес", async () => {
    state = { enabled: true, active: true, restart_required: false, env_override: false };

    render(<LanQrPanel />);

    expect(await screen.findByText("http://192.168.1.5:8756/?token=t")).toBeTruthy();
    await waitFor(() => expect(screen.getByRole("img")).toBeTruthy());
  });

  it("переключатель заблокирован, когда адрес задан переменной окружения", async () => {
    state = { enabled: false, active: true, restart_required: false, env_override: true };

    render(<LanQrPanel />);

    const toggle = (await screen.findByRole("checkbox")) as HTMLInputElement;
    expect(toggle.disabled).toBe(true);
    expect(screen.getByText("Адрес задан переменной ASSISTANT_BIND_HOST.")).toBeTruthy();
  });
});
