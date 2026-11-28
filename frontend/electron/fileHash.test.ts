import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { FileHashMismatchError, sha256File, verifyFileSha256 } from "./fileHash";

const CONTENT: string = "silero weights stand-in";
const CONTENT_SHA256: string = createHash("sha256").update(CONTENT).digest("hex");

let tempDir: string;

async function exists(filePath: string): Promise<boolean> {
  return fs
    .access(filePath)
    .then(() => true)
    .catch(() => false);
}

beforeEach(async () => {
  tempDir = await fs.mkdtemp(path.join(os.tmpdir(), "nabve-filehash-"));
});

afterEach(async () => {
  await fs.rm(tempDir, { recursive: true, force: true });
});

describe("sha256File", () => {
  it("считает хэш потоково", async () => {
    const filePath: string = path.join(tempDir, "model.pt");
    await fs.writeFile(filePath, CONTENT);
    expect(await sha256File(filePath)).toBe(CONTENT_SHA256);
  });
});

describe("verifyFileSha256", () => {
  it("совпадение — файл остаётся", async () => {
    const filePath: string = path.join(tempDir, "model.pt");
    await fs.writeFile(filePath, CONTENT);
    await expect(verifyFileSha256(filePath, CONTENT_SHA256.toUpperCase())).resolves.toBeUndefined();
    expect(await exists(filePath)).toBe(true);
  });

  it("несовпадение — файл удалён, понятная ошибка", async () => {
    const filePath: string = path.join(tempDir, "model.pt");
    await fs.writeFile(filePath, "tampered");
    const result: Promise<void> = verifyFileSha256(filePath, CONTENT_SHA256);
    await expect(result).rejects.toBeInstanceOf(FileHashMismatchError);
    await expect(result).rejects.toThrow(/SHA-256 mismatch/);
    expect(await exists(filePath)).toBe(false);
  });

  it("ошибка чтения — отклоняется с ошибкой", async () => {
    const filePath: string = path.join(tempDir, "missing.pt");
    await expect(verifyFileSha256(filePath, CONTENT_SHA256)).rejects.toThrow(/Cannot read .*missing\.pt/);
    expect(await exists(filePath)).toBe(false);
  });

  it("ошибка чтения каталога вместо файла", async () => {
    const dirPath: string = path.join(tempDir, "dir.pt");
    await fs.mkdir(dirPath);
    await expect(verifyFileSha256(dirPath, CONTENT_SHA256)).rejects.toThrow(/Cannot read/);
  });
});
