import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ConversationTurn, VoiceQueryResponse } from "../types";
import { TextChat } from "./TextChat";

interface RecordedRequest {
  url: string;
  method: string;
  body: unknown;
}

let requests: RecordedRequest[] = [];
let turns: ConversationTurn[] = [];
let queryResponse: VoiceQueryResponse;
let queryFails: boolean = false;
let clearFails: boolean = false;
let confirmResult: Omit<typeof COMMAND_OK, "token"> & { token: string | null } = { status: "executed", command: "x", message: "", token: null, result: null };

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function turn(role: ConversationTurn["role"], text: string, timestamp: string = new Date().toISOString()): ConversationTurn {
  return { timestamp, role, text, source: "text" };
}

function reply(overrides: Partial<VoiceQueryResponse> = {}): VoiceQueryResponse {
  return {
    transcribed_text: "",
    reply_text: "",
    language: "ru",
    audio_wav_base64: null,
    status: "executed",
    token: null,
    ...overrides,
  };
}

const COMMAND_OK = { status: "executed", command: "x", message: "", token: null, result: null };

beforeEach(() => {
  confirmResult = { ...COMMAND_OK };
  requests = [];
  turns = [];
  queryResponse = reply();
  queryFails = false;
  clearFails = false;
  Element.prototype.scrollTo = vi.fn();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
      requests.push({ url, method, body });
      if (url.startsWith("/api/conversation?")) {
        return jsonResponse(turns);
      }
      if (url === "/api/voice/text_query") {
        if (queryFails) {
          return jsonResponse({ detail: "boom" }, 500);
        }
        const text = (body as { text: string }).text;
        turns = [...turns, turn("user", text), turn("assistant", `ответ: ${text}`)];
        return jsonResponse(queryResponse);
      }
      if (url === "/api/command/confirm") {
        turns = [...turns, turn("assistant", "выполнено")];
        return jsonResponse(confirmResult);
      }
      if (url === "/api/conversation/clear") {
        if (clearFails) {
          return jsonResponse({}, 500);
        }
        turns = [];
        return jsonResponse(COMMAND_OK);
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

function input(): HTMLInputElement {
  return screen.getByPlaceholderText("Например: открой стим") as HTMLInputElement;
}

describe("TextChat", () => {
  it("загружает ленту и подписывает день", async () => {
    turns = [turn("user", "привет"), turn("assistant", "здравствуйте")];
    render(<TextChat />);
    expect(await screen.findByText("здравствуйте")).toBeTruthy();
    expect(screen.getByText("Сегодня")).toBeTruthy();
    expect(requests[0]?.url).toBe("/api/conversation?limit=200");
  });

  it("вчерашние сообщения подписаны «Вчера»", async () => {
    const yesterday = new Date();
    yesterday.setDate(yesterday.getDate() - 1);
    turns = [turn("user", "старое", yesterday.toISOString()), turn("user", "новое")];
    render(<TextChat />);
    await screen.findByText("новое");
    expect(screen.getByText("Вчера")).toBeTruthy();
    expect(screen.getByText("Сегодня")).toBeTruthy();
  });

  it("пустая лента — подсказка", async () => {
    render(<TextChat />);
    await waitFor(() => expect(requests.length).toBeGreaterThan(0));
    expect(screen.getByText(/Напишите команду или вопрос/)).toBeTruthy();
  });

  it("отправка по Enter: оптимистичное сообщение, затем ответ сервера", async () => {
    render(<TextChat />);
    await waitFor(() => expect(requests.length).toBe(1));
    fireEvent.change(input(), { target: { value: "  открой стим " } });
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(screen.getByText("открой стим")).toBeTruthy();
    expect(input().value).toBe("");
    expect(await screen.findByText("ответ: открой стим")).toBeTruthy();
    expect(requests.find((request) => request.url === "/api/voice/text_query")?.body).toEqual({
      text: "открой стим",
      language: "ru",
    });
    expect(screen.getAllByText("открой стим")).toHaveLength(1);
  });

  it("кнопка отправки неактивна для пустого ввода", async () => {
    render(<TextChat />);
    const send = screen.getByRole("button", { name: "Отправить" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.change(input(), { target: { value: "   " } });
    expect(send.disabled).toBe(true);
    fireEvent.keyDown(input(), { key: "Enter" });
    await waitFor(() => expect(requests.length).toBeGreaterThan(0));
    expect(requests.some((request) => request.url === "/api/voice/text_query")).toBe(false);
  });

  it("ошибка отправки показывается пользователю", async () => {
    queryFails = true;
    render(<TextChat />);
    fireEvent.change(input(), { target: { value: "привет" } });
    fireEvent.click(screen.getByRole("button", { name: "Отправить" }));
    expect(await screen.findByText("Не удалось отправить сообщение.")).toBeTruthy();
  });

  it("требуемое подтверждение показывает кнопки и отправляет решение", async () => {
    queryResponse = reply({ status: "confirmation_required", token: "tok-1" });
    render(<TextChat />);
    fireEvent.change(input(), { target: { value: "удали папку" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    const confirm = await screen.findByRole("button", { name: "Подтвердить" });
    expect(screen.queryByPlaceholderText("Например: открой стим")).toBeNull();
    fireEvent.click(confirm);
    expect(await screen.findByText("выполнено")).toBeTruthy();
    expect(requests.find((request) => request.url === "/api/command/confirm")?.body).toEqual({
      token: "tok-1",
      approved: true,
    });
    expect(screen.getByPlaceholderText("Например: открой стим")).toBeTruthy();
  });

  it("ошибка выполнения после подтверждения показывается", async () => {
    confirmResult = { ...COMMAND_OK, status: "failed", message: "Папка не найдена." };
    queryResponse = reply({ status: "confirmation_required", token: "tok-3" });
    render(<TextChat />);
    fireEvent.change(input(), { target: { value: "удали папку" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    fireEvent.click(await screen.findByRole("button", { name: "Подтвердить" }));
    expect(await screen.findByText("Папка не найдена.")).toBeTruthy();
  });

  it("после подтверждения плана спрашивает об опасном шаге", async () => {
    confirmResult = { ...COMMAND_OK, status: "confirmation_required", message: "Удалить?", token: "tok-step" };
    queryResponse = reply({ status: "confirmation_required", token: "tok-plan" });
    render(<TextChat />);
    fireEvent.change(input(), { target: { value: "открой стим и удали папку" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    fireEvent.click(await screen.findByRole("button", { name: "Подтвердить" }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Подтвердить" }).hasAttribute("disabled")).toBe(false),
    );
    confirmResult = { ...COMMAND_OK };
    fireEvent.click(screen.getByRole("button", { name: "Подтвердить" }));
    expect(await screen.findByPlaceholderText("Например: открой стим")).toBeTruthy();
    const tokens = requests
      .filter((request) => request.url === "/api/command/confirm")
      .map((request) => (request.body as { token: string }).token);
    expect(tokens).toEqual(["tok-plan", "tok-step"]);
  });

  it("отмена подтверждения отправляет approved=false", async () => {
    queryResponse = reply({ status: "confirmation_required", token: "tok-2" });
    render(<TextChat />);
    fireEvent.change(input(), { target: { value: "выключи ПК" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    fireEvent.click(await screen.findByRole("button", { name: "Отмена" }));
    await waitFor(() =>
      expect(requests.find((request) => request.url === "/api/command/confirm")?.body).toEqual({
        token: "tok-2",
        approved: false,
      }),
    );
  });

  it("очистка контекста спрашивает подтверждение", async () => {
    turns = [turn("user", "секрет")];
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(<TextChat />);
    await screen.findByText("секрет");
    const clear = screen.getByRole("button", { name: /Контекст/ });
    fireEvent.click(clear);
    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(requests.some((request) => request.url === "/api/conversation/clear")).toBe(false);
    fireEvent.click(clear);
    await waitFor(() => expect(screen.queryByText("секрет")).toBeNull());
    expect(requests.find((request) => request.url === "/api/conversation/clear")?.method).toBe("POST");
  });

  it("ошибка очистки показывается", async () => {
    clearFails = true;
    vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<TextChat />);
    fireEvent.click(screen.getByRole("button", { name: /Контекст/ }));
    expect(await screen.findByText("Не удалось очистить контекст.")).toBeTruthy();
  });
});
