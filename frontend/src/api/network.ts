import { requestJson } from "./client";

export interface LanAccessState {
  enabled: boolean;
  active: boolean;
  restart_required: boolean;
  env_override: boolean;
}

export function getLanAccess(): Promise<LanAccessState> {
  return requestJson<LanAccessState>("/api/network/lan");
}

export function setLanAccess(enabled: boolean): Promise<LanAccessState> {
  return requestJson<LanAccessState>("/api/network/lan", { method: "PUT", body: JSON.stringify({ enabled }) });
}
