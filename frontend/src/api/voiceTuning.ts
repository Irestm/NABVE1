import { requestForm, requestJson } from "./client";
import type { components } from "./generated";

export type TuningState = components["schemas"]["TuningStateModel"];
export type TuningSample = components["schemas"]["TuningSampleModel"];
export type TuningLanguage = components["schemas"]["TuningStartRequest"]["language"];

const BASE_PATH = "/api/voice/tuning";

export function getTuningState(): Promise<TuningState> {
  return requestJson<TuningState>(BASE_PATH);
}

export async function startTuning(language: TuningLanguage): Promise<string[]> {
  const body = await requestJson<components["schemas"]["TuningPhrasesModel"]>(`${BASE_PATH}/start`, {
    method: "POST",
    body: JSON.stringify({ language }),
  });
  return body.phrases;
}

export function cancelTuning(): Promise<TuningState> {
  return requestJson<TuningState>(`${BASE_PATH}/cancel`, { method: "POST" });
}

export function sendTuningSample(index: number, audio: Blob): Promise<TuningSample> {
  const form = new FormData();
  form.append("audio", audio, "sample.webm");
  form.append("index", String(index));
  return requestForm<TuningSample>(`${BASE_PATH}/samples`, form);
}

export function finishTuning(tryLargeModel: boolean): Promise<TuningState> {
  return requestJson<TuningState>(`${BASE_PATH}/finish`, {
    method: "POST",
    body: JSON.stringify({ try_large_model: tryLargeModel }),
  });
}

export function savePersonalWords(words: string[]): Promise<TuningState> {
  return requestJson<TuningState>(`${BASE_PATH}/words`, { method: "PUT", body: JSON.stringify({ words }) });
}

export function resetTuning(): Promise<TuningState> {
  return requestJson<TuningState>(`${BASE_PATH}/reset`, { method: "POST" });
}
