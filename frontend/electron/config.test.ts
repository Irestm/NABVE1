import { describe, expect, it } from "vitest";
import { BACKEND_BASE_URL, BACKEND_HOST, BACKEND_PORT, DEV_SERVER_URL } from "./config";

describe("config", () => {
  it("бэкенд слушает только loopback", () => {
    expect(BACKEND_HOST).toBe("127.0.0.1");
    expect(Number.isInteger(BACKEND_PORT)).toBe(true);
    expect(BACKEND_BASE_URL).toBe(`http://127.0.0.1:${BACKEND_PORT}`);
    expect(new URL(BACKEND_BASE_URL).hostname).toBe("127.0.0.1");
  });

  it("dev-сервер Vite на loopback и на другом порту", () => {
    const dev = new URL(DEV_SERVER_URL);
    expect(dev.hostname).toBe("127.0.0.1");
    expect(dev.port).not.toBe(String(BACKEND_PORT));
  });
});
