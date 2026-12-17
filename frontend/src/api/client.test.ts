import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from "vitest";

type ClientModule = typeof import("./client");

interface RecordedCall {
  url: string;
  init: RequestInit;
}

let calls: RecordedCall[] = [];
let nextResponse: () => Response = () => jsonResponse({});
let fetchMock: Mock<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>;

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function textResponse(body: string, status: number): Response {
  return new Response(body, { status, headers: { "Content-Type": "text/html" } });
}

function headersOf(call: RecordedCall | undefined): Record<string, string> {
  return (call?.init.headers ?? {}) as Record<string, string>;
}

async function loadClient(): Promise<ClientModule> {
  vi.resetModules();
  return import("./client");
}

beforeEach(() => {
  calls = [];
  nextResponse = () => jsonResponse({});
  window.localStorage.clear();
  window.history.replaceState(null, "", "/");
  fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({ url: String(input), init: init ?? {} });
    return nextResponse();
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  delete window.assistantAPI;
  window.localStorage.clear();
});

describe("токен API", () => {
  it("в Electron берёт базовый URL и токен из preload", async () => {
    window.assistantAPI = { backendBaseUrl: "http://127.0.0.1:8756", apiToken: "electron-token" };
    const client = await loadClient();
    nextResponse = () => jsonResponse({ ok: true });
    await expect(client.requestJson<{ ok: boolean }>("/api/status")).resolves.toEqual({ ok: true });
    expect(calls[0]?.url).toBe("http://127.0.0.1:8756/api/status");
    expect(headersOf(calls[0])).toEqual({ "Content-Type": "application/json", "X-Assistant-Token": "electron-token", "X-Assistant-Language": "ru" });
  });

  it("в браузере читает ?token=, сохраняет его и убирает из адресной строки", async () => {
    window.history.replaceState(null, "", "/app?token=lan%20secret&tab=chat#voice");
    const client = await loadClient();
    await client.requestJson("/api/status");
    expect(calls[0]?.url).toBe("/api/status");
    expect(headersOf(calls[0])["X-Assistant-Token"]).toBe("lan secret");
    expect(window.localStorage.getItem("assistantApiToken")).toBe("lan secret");
    expect(window.location.pathname).toBe("/app");
    expect(window.location.search).toBe("?tab=chat");
    expect(window.location.hash).toBe("#voice");
  });

  it("убирает знак вопроса, если кроме токена параметров не было", async () => {
    window.history.replaceState(null, "", "/app?token=abc");
    await loadClient();
    expect(window.location.search).toBe("");
    expect(window.location.pathname).toBe("/app");
  });

  it("после перезагрузки берёт токен из localStorage", async () => {
    window.localStorage.setItem("assistantApiToken", "stored-token");
    const client = await loadClient();
    await client.getStatus();
    expect(headersOf(calls[0])["X-Assistant-Token"]).toBe("stored-token");
  });

  it("токен из preload важнее localStorage и параметра", async () => {
    window.localStorage.setItem("assistantApiToken", "stored-token");
    window.history.replaceState(null, "", "/?token=url-token");
    window.assistantAPI = { backendBaseUrl: "", apiToken: "electron-token" };
    const client = await loadClient();
    await client.getStatus();
    expect(headersOf(calls[0])["X-Assistant-Token"]).toBe("electron-token");
    expect(window.location.search).toBe("?token=url-token");
  });

  it("без токена отправляет пустой заголовок", async () => {
    const client = await loadClient();
    await client.getStatus();
    expect(headersOf(calls[0])["X-Assistant-Token"]).toBe("");
  });

  it("не падает, если localStorage недоступен", async () => {
    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    const client = await loadClient();
    await client.getStatus();
    expect(headersOf(calls[0])["X-Assistant-Token"]).toBe("");
    expect(errorSpy).toHaveBeenCalled();
  });

  it("добавляет токен параметром в URL для <audio>/<img>", async () => {
    window.assistantAPI = { backendBaseUrl: "http://127.0.0.1:8756", apiToken: "a&b c" };
    const client = await loadClient();
    expect(client.getMeetingRecordingAudioUrl(7)).toBe(
      "http://127.0.0.1:8756/api/meetings/recordings/7/audio?token=a%26b%20c",
    );
    expect(client.gesturePreviewUrl()).toMatch(/^http:\/\/127\.0\.0\.1:8756\/api\/gesture\/preview\?t=\d+&token=a%26b%20c$/);
  });
});

describe("requestJson", () => {
  it("передаёт метод, тело и дополнительные заголовки", async () => {
    const client = await loadClient();
    await client.requestJson("/api/x", { method: "POST", body: "{}", headers: { "X-Extra": "1" } });
    expect(calls[0]?.init.method).toBe("POST");
    expect(calls[0]?.init.body).toBe("{}");
    expect(headersOf(calls[0])).toEqual({ "Content-Type": "application/json", "X-Assistant-Token": "", "X-Assistant-Language": "ru", "X-Extra": "1" });
  });

  it("на 401 бросает detail из ответа FastAPI", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ detail: "Invalid or missing API token" }, 401);
    await expect(client.getStatus()).rejects.toThrow("Invalid or missing API token");
  });

  it("приводит нестроковый detail к строке", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ detail: 42 }, 422);
    await expect(client.getStatus()).rejects.toThrow("42");
  });

  it("на ошибку без JSON-тела сообщает статус", async () => {
    const client = await loadClient();
    nextResponse = () => textResponse("<html>Bad gateway</html>", 502);
    await expect(client.getStatus()).rejects.toThrow("Request to /api/status failed with status 502");
  });

  it("на JSON без detail сообщает статус", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ error: "nope" }, 500);
    await expect(client.getStatus()).rejects.toThrow("Request to /api/status failed with status 500");
  });

  it("пробрасывает сетевую ошибку fetch", async () => {
    const client = await loadClient();
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await expect(client.getStatus()).rejects.toThrow("Failed to fetch");
  });

  it("бросает, если успешный ответ — не JSON", async () => {
    const client = await loadClient();
    nextResponse = () => textResponse("ok", 200);
    await expect(client.getStatus()).rejects.toThrow();
  });
});

describe("requestStream", () => {
  it("отправляет POST для SSE и возвращает сам ответ", async () => {
    window.assistantAPI = { backendBaseUrl: "http://h", apiToken: "t" };
    const client = await loadClient();
    const controller = new AbortController();
    const response = new Response("event: done\ndata: {}\n\n", { status: 200, headers: { "Content-Type": "text/event-stream" } });
    nextResponse = () => response;
    await expect(client.requestStream("/api/stream", { text: "hi" }, controller.signal)).resolves.toBe(response);
    expect(calls[0]?.url).toBe("http://h/api/stream");
    expect(calls[0]?.init.method).toBe("POST");
    expect(calls[0]?.init.body).toBe(JSON.stringify({ text: "hi" }));
    expect(calls[0]?.init.signal).toBe(controller.signal);
    expect(headersOf(calls[0])).toEqual({
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      "X-Assistant-Token": "t",
      "X-Assistant-Language": "ru",
    });
  });

  it("на ошибку бросает detail", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ detail: "Провайдер недоступен" }, 503);
    await expect(client.requestStream("/api/stream", {}, new AbortController().signal)).rejects.toThrow(
      "Провайдер недоступен",
    );
  });

  it("бросает, если у успешного ответа нет тела", async () => {
    const client = await loadClient();
    nextResponse = () => new Response(null, { status: 200 });
    await expect(client.requestStream("/api/stream", {}, new AbortController().signal)).rejects.toThrow(
      "Request to /api/stream failed with status 200",
    );
  });
});

describe("requestForm", () => {
  it("не ставит Content-Type, чтобы браузер сам задал boundary", async () => {
    const client = await loadClient();
    const form = new FormData();
    form.append("a", "1");
    nextResponse = () => jsonResponse({ id: 1 });
    await expect(client.requestForm<{ id: number }>("/api/upload", form)).resolves.toEqual({ id: 1 });
    expect(calls[0]?.init.body).toBe(form);
    expect(headersOf(calls[0])).toEqual({ "X-Assistant-Token": "", "X-Assistant-Language": "ru" });
  });

  it("на ошибку бросает detail", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ detail: "Файл слишком большой" }, 413);
    await expect(client.requestForm("/api/upload", new FormData())).rejects.toThrow("Файл слишком большой");
  });
});

describe("обёртки над командами", () => {
  it("runCommand шлёт имя и параметры", async () => {
    const client = await loadClient();
    await client.runCommand("set_volume", { level: 30 });
    expect(calls[0]?.url).toBe("/api/command");
    expect(JSON.parse(String(calls[0]?.init.body))).toEqual({ command: "set_volume", params: { level: 30 } });
  });

  it("listPluginSuggestions возвращает [] на неожиданный ответ", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ status: "executed", result: { suggestions: "oops" } });
    await expect(client.listPluginSuggestions()).resolves.toEqual([]);
  });

  it("getProfileFact возвращает null для нестрокового значения", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ status: "executed", result: { value: 5 } });
    await expect(client.getProfileFact("k")).resolves.toBeNull();
    nextResponse = () => jsonResponse({ status: "executed", result: { value: "v" } });
    await expect(client.getProfileFact("k")).resolves.toBe("v");
  });

  it("listCustomCommands разворачивает поле commands", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ commands: [{ id: "c1" }] });
    await expect(client.listCustomCommands()).resolves.toEqual([{ id: "c1" }]);
  });
});

describe("загрузки файлов", () => {
  it("sendVoiceQuery добавляет язык только если он задан", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ reply_text: "ok" });
    await client.sendVoiceQuery(new Blob(["a"]), "q.webm", "uk");
    await client.sendVoiceQuery(new Blob(["a"]));
    const withLanguage = calls[0]?.init.body as FormData;
    const withoutLanguage = calls[1]?.init.body as FormData;
    expect(withLanguage.get("language")).toBe("uk");
    expect(withoutLanguage.has("language")).toBe(false);
    expect((withoutLanguage.get("audio") as File).name).toBe("query.webm");
  });

  it("sendVoiceQuery бросает со статусом", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ detail: "x" }, 500);
    await expect(client.sendVoiceQuery(new Blob(["a"]))).rejects.toThrow("Voice query failed with status 500");
  });

  it("transcribeAudio возвращает текст", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ text: "привет" });
    await expect(client.transcribeAudio(new Blob(["a"]))).resolves.toBe("привет");
    expect(calls[0]?.url).toBe("/api/voice/transcribe");
  });

  it("saveCustomCommand собирает только заданные поля формы", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ id: "c1" });
    await client.saveCustomCommand({ triggerPhrase: "открой почту", actionType: "open_link", url: "https://mail" });
    const form = calls[0]?.init.body as FormData;
    expect([...form.keys()].sort()).toEqual(["action_type", "trigger_phrase", "url"]);
    expect(form.get("url")).toBe("https://mail");
  });

  it("saveCustomCommand бросает на ошибку", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({}, 400);
    await expect(client.saveCustomCommand({ triggerPhrase: "x", actionType: "open_link" })).rejects.toThrow(
      "Saving the custom command failed with status 400",
    );
  });

  it("deleteCustomCommand экранирует id", async () => {
    const client = await loadClient();
    await client.deleteCustomCommand("a/b c");
    expect(calls[0]?.url).toBe("/api/custom_commands/a%2Fb%20c");
    expect(calls[0]?.init.method).toBe("DELETE");
  });

  it("uploadMeetingRecordingChunk добавляет текст ответа в ошибку", async () => {
    const client = await loadClient();
    nextResponse = () => textResponse("disk full", 507);
    await expect(client.uploadMeetingRecordingChunk(3, new Blob(["x"]))).rejects.toThrow(
      "Chunk upload failed with status 507: disk full",
    );
  });

  it("uploadMeetingRecordingChunk возвращает размер", async () => {
    const client = await loadClient();
    nextResponse = () => jsonResponse({ size_bytes: 1024 });
    await expect(client.uploadMeetingRecordingChunk(3, new Blob(["x"]))).resolves.toBe(1024);
    expect(calls[0]?.url).toBe("/api/meetings/recordings/3/chunk");
  });
});
