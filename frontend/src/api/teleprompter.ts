import { requestForm, requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type ScriptSummary = Schema<"ScriptSummaryModel">;
export type Script = Schema<"ScriptModel">;
export type PrompterSettings = Schema<"PrompterSettings">;
export type PrompterKeys = Schema<"PrompterKeys">;
export type PrompterKey = keyof PrompterKeys;
export type ImportedText = Schema<"ImportedTextModel">;

const ROOT = "/api/teleprompter";

export function listScripts(): Promise<ScriptSummary[]> {
  return requestJson<ScriptSummary[]>(`${ROOT}/scripts`);
}

export function getScript(scriptId: number): Promise<Script> {
  return requestJson<Script>(`${ROOT}/scripts/${scriptId}`);
}

export function createScript(title: string, content: string): Promise<Script> {
  return requestJson<Script>(`${ROOT}/scripts`, {
    method: "POST",
    body: jsonBody<"ScriptRequest">({ title, content }),
  });
}

export function updateScript(scriptId: number, title: string, content: string): Promise<Script> {
  return requestJson<Script>(`${ROOT}/scripts/${scriptId}`, {
    method: "PUT",
    body: jsonBody<"ScriptRequest">({ title, content }),
  });
}

export function deleteScript(scriptId: number): Promise<unknown> {
  return requestJson(`${ROOT}/scripts/${scriptId}`, { method: "DELETE" });
}

export function importDocument(file: File): Promise<ImportedText> {
  const form = new FormData();
  form.append("file", file);
  return requestForm<ImportedText>(`${ROOT}/import`, form);
}

export function getPrompterSettings(): Promise<PrompterSettings> {
  return requestJson<PrompterSettings>(`${ROOT}/settings`);
}

export function savePrompterSettings(settings: PrompterSettings): Promise<PrompterSettings> {
  return requestJson<PrompterSettings>(`${ROOT}/settings`, {
    method: "PUT",
    body: jsonBody<"PrompterSettings">(settings),
  });
}
