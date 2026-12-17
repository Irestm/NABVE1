import { requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type LanAccessState = Schema<"LanAccessState">;

export function getLanAccess(): Promise<LanAccessState> {
  return requestJson<LanAccessState>("/api/network/lan");
}

export function setLanAccess(enabled: boolean): Promise<LanAccessState> {
  return requestJson<LanAccessState>("/api/network/lan", { method: "PUT", body: jsonBody<"LanAccessUpdate">({ enabled }) });
}
