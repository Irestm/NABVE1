import net from "node:net";
import { afterEach, describe, expect, it } from "vitest";
import { isPortFree } from "./portCheck";

const HOST = "127.0.0.1";
let occupier: net.Server | null = null;

function occupyFreePort(): Promise<number> {
  return new Promise((resolve) => {
    const server: net.Server = net.createServer();
    server.listen(0, HOST, () => {
      occupier = server;
      resolve((server.address() as net.AddressInfo).port);
    });
  });
}

afterEach(async () => {
  const server: net.Server | null = occupier;
  occupier = null;
  if (server) {
    await new Promise<void>((resolve) => server.close(() => resolve()));
  }
});

describe("isPortFree", () => {
  it("видит, что порт занят другой программой", async () => {
    const port: number = await occupyFreePort();
    expect(await isPortFree(HOST, port)).toBe(false);
  });

  it("видит свободный порт и сразу его отпускает", async () => {
    const port: number = await occupyFreePort();
    await new Promise<void>((resolve) => occupier?.close(() => resolve()));
    occupier = null;
    expect(await isPortFree(HOST, port)).toBe(true);
    expect(await isPortFree(HOST, port)).toBe(true);
  });
});
