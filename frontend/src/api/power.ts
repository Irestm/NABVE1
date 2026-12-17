import { requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type PowerMode = PowerStatus["mode"];
export type WorkerDevice = NonNullable<PowerStatus["worker_device"]>;
export type PowerStatus = Schema<"PowerStateModel">;
export type PowerSettingsUpdate = Schema<"PowerSettingsUpdate">;

export const IDLE_TIMEOUT_MIN_S = 10;
export const IDLE_TIMEOUT_MAX_S = 86400;

export function getPowerStatus(): Promise<PowerStatus> {
  return requestJson<PowerStatus>("/api/power");
}

export function updatePowerSettings(update: PowerSettingsUpdate): Promise<PowerStatus> {
  return requestJson<PowerStatus>("/api/power/settings", {
    method: "PUT",
    body: jsonBody<"PowerSettingsUpdate">(update),
  });
}
