import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { deleteProviderKey, getProviders, getProvidersHealth, saveProviderKey, updateProvidersConfig } from "./providers";

interface RecordedCall {
  url: string;
  init: RequestInit;
}

let calls: RecordedCall[] = [];
let responseStatus: number = 200;
let responseBody: unknown = {};

beforeEach(() => {
  calls = [];
  responseStatus = 200;
  responseBody = {};
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      calls.push({ url: String(input), init: init ?? {} });
      return new Response(JSON.stringify(responseBody), { status: responseStatus });
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("providers api", () => {
  it("читает обзор и здоровье провайдеров", async () => {
    responseBody = [{ name: "ollama", status: "ok" }];
    await expect(getProvidersHealth()).resolves.toEqual([{ name: "ollama", status: "ok" }]);
    await getProviders();
    expect(calls.map((call) => call.url)).toEqual(["/api/providers/health", "/api/providers"]);
  });

  it("updateProvidersConfig отправляет PUT с частичным обновлением", async () => {
    await updateProvidersConfig({ chains: { default: ["ollama", "gemini_api"] } });
    expect(calls[0]?.url).toBe("/api/providers/config");
    expect(calls[0]?.init.method).toBe("PUT");
    expect(JSON.parse(String(calls[0]?.init.body))).toEqual({ chains: { default: ["ollama", "gemini_api"] } });
  });

  it("экранирует имя провайдера в пути ключа", async () => {
    await saveProviderKey("a/b", "sk-1");
    expect(calls[0]?.url).toBe("/api/providers/a%2Fb/key");
    expect(JSON.parse(String(calls[0]?.init.body))).toEqual({ api_key: "sk-1" });
    await deleteProviderKey("groq_api");
    expect(calls[1]?.url).toBe("/api/providers/groq_api/key");
    expect(calls[1]?.init.method).toBe("DELETE");
  });

  it("пробрасывает detail при отклонённом ключе", async () => {
    responseStatus = 400;
    responseBody = { detail: "Ключ не прошёл проверку" };
    await expect(saveProviderKey("openai_api", "bad")).rejects.toThrow("Ключ не прошёл проверку");
  });
});
