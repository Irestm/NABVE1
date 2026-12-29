import { requestJson } from "./client";
import type { Schema } from "./schema";

export type StoredPin = Schema<"PinModel">;

const PINS = "/api/quick-panel/pins";

export function listPins(): Promise<StoredPin[]> {
  return requestJson<StoredPin[]>(PINS);
}

export function savePins(pins: StoredPin[]): Promise<StoredPin[]> {
  return requestJson<StoredPin[]>(PINS, { method: "PUT", body: JSON.stringify(pins) });
}
