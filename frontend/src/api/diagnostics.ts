import { requestBlob, requestJson } from "./client";

export type ServiceState = "running" | "stopped" | "degraded" | "failed";

export interface ServiceHealth {
  name: string;
  state: ServiceState;
  error: string | null;
}

export interface DiagnosticsOverview {
  app_version: string;
  services: ServiceHealth[];
}

export function getDiagnostics(): Promise<DiagnosticsOverview> {
  return requestJson<DiagnosticsOverview>("/api/diagnostics");
}

export function createDiagnosticsReport(includeContent: boolean): Promise<Blob> {
  return requestBlob("/api/diagnostics/report", {
    method: "POST",
    body: JSON.stringify({ include_content: includeContent }),
  });
}
