import { requestJson } from "./client";

export type BackupKind = "migration" | "manual" | "before_restore";

export interface Backup {
  name: string;
  database: string;
  created_at: string;
  size_bytes: number;
  kind: BackupKind;
}

export interface RestoreResult {
  restore_id: string;
  backup: string;
  finished_at: string;
  error: string | null;
}

export interface BackupsOverview {
  backups: Backup[];
  last_restore: RestoreResult | null;
}

export interface RestoreAccepted {
  restore_id: string;
  restarting: boolean;
}

export function getBackups(): Promise<BackupsOverview> {
  return requestJson<BackupsOverview>("/api/backups");
}

export function createBackup(): Promise<BackupsOverview> {
  return requestJson<BackupsOverview>("/api/backups", { method: "POST" });
}

export function restoreBackup(name: string): Promise<RestoreAccepted> {
  return requestJson<RestoreAccepted>("/api/backups/restore", { method: "POST", body: JSON.stringify({ name }) });
}
