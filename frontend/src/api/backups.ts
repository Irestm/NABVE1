import { requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type BackupKind = Backup["kind"];
export type Backup = Schema<"BackupModel">;
export type RestoreResult = Schema<"RestoreResult">;
export type BackupsOverview = Schema<"BackupsOverview">;
export type RestoreAccepted = Schema<"RestoreAccepted">;

export function getBackups(): Promise<BackupsOverview> {
  return requestJson<BackupsOverview>("/api/backups");
}

export function createBackup(): Promise<BackupsOverview> {
  return requestJson<BackupsOverview>("/api/backups", { method: "POST" });
}

export function restoreBackup(name: string): Promise<RestoreAccepted> {
  return requestJson<RestoreAccepted>("/api/backups/restore", { method: "POST", body: jsonBody<"RestoreRequest">({ name }) });
}
