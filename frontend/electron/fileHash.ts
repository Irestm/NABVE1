import { createHash, Hash } from "node:crypto";
import { createReadStream, ReadStream } from "node:fs";
import fs from "node:fs/promises";

export class FileHashMismatchError extends Error {
  readonly filePath: string;
  readonly expected: string;
  readonly actual: string;

  constructor(filePath: string, expected: string, actual: string) {
    super(`SHA-256 mismatch for ${filePath}: expected ${expected}, got ${actual}. The file was deleted.`);
    this.name = "FileHashMismatchError";
    this.filePath = filePath;
    this.expected = expected;
    this.actual = actual;
  }
}

export function sha256File(filePath: string): Promise<string> {
  return new Promise<string>((resolve, reject) => {
    const hash: Hash = createHash("sha256");
    const stream: ReadStream = createReadStream(filePath);
    stream.on("data", (chunk: string | Buffer) => {
      hash.update(chunk);
    });
    stream.on("error", reject);
    stream.on("end", () => resolve(hash.digest("hex")));
  });
}

function removeQuietly(filePath: string): Promise<void> {
  return fs.rm(filePath, { force: true }).catch(() => undefined);
}

export async function verifyFileSha256(filePath: string, expectedSha256: string): Promise<void> {
  const expected: string = expectedSha256.trim().toLowerCase();
  let actual: string;
  try {
    actual = await sha256File(filePath);
  } catch (error: unknown) {
    await removeQuietly(filePath);
    throw new Error(`Cannot read ${filePath} to verify its SHA-256: ${String(error)}`, { cause: error });
  }
  if (actual !== expected) {
    await removeQuietly(filePath);
    throw new FileHashMismatchError(filePath, expected, actual);
  }
}
