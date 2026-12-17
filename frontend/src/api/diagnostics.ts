import { requestBlob, requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type ServiceState = ServiceHealth["state"];
export type ServiceHealth = Schema<"ServiceHealthResponse">;
export type DiagnosticsOverview = Schema<"DiagnosticsOverview">;

export function getDiagnostics(): Promise<DiagnosticsOverview> {
  return requestJson<DiagnosticsOverview>("/api/diagnostics");
}

export function createDiagnosticsReport(includeContent: boolean): Promise<Blob> {
  return requestBlob("/api/diagnostics/report", {
    method: "POST",
    body: jsonBody<"ReportRequest">({ include_content: includeContent }),
  });
}
