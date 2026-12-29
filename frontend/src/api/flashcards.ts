import { requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type Overview = Schema<"OverviewModel">;
export type SetSummary = Schema<"SetSummaryModel">;
export type SetDetails = Schema<"SetDetailsModel">;
export type Streak = Schema<"StreakModel">;
export type NewDay = Schema<"NewDayModel">;
export type AddResult = Schema<"AddResultModel">;
export type ImportedSet = Schema<"ImportedSetModel">;
export type MergePreview = Schema<"MergePreviewModel">;
export type Game = Schema<"GameModel">;
export type GameMode = Schema<"StartGameRequest">["mode"];
export type Question = Schema<"QuestionModel">;
export type Feedback = Schema<"FeedbackModel">;
export type Word = Schema<"WordModel">;
export type GameAction = Omit<Schema<"ActionRequest">, "step">;

const ROOT = "/api/flashcards";
export const PROBLEM_SET_ID = 0;

export function getOverview(): Promise<Overview> {
  return requestJson<Overview>(`${ROOT}/sets`);
}

export function getSet(setId: number): Promise<SetDetails> {
  return requestJson<SetDetails>(`${ROOT}/sets/${setId}`);
}

export function createSet(title: string, text: string, lang: string | null): Promise<AddResult> {
  return requestJson<AddResult>(`${ROOT}/sets`, {
    method: "POST",
    body: jsonBody<"CreateSetRequest">({ title, text, lang }),
  });
}

export function deleteSet(setId: number): Promise<unknown> {
  return requestJson(`${ROOT}/sets/${setId}`, { method: "DELETE" });
}

export function addTerms(setId: number, text: string): Promise<AddResult> {
  return requestJson<AddResult>(`${ROOT}/sets/${setId}/terms`, {
    method: "POST",
    body: jsonBody<"TextRequest">({ text }),
  });
}

export function setVoiceLanguage(setId: number, lang: string | null): Promise<unknown> {
  return requestJson(`${ROOT}/sets/${setId}/language`, { method: "PUT", body: jsonBody<"LanguageRequest">({ lang }) });
}

export async function getSetPrompt(): Promise<string> {
  return (await requestJson<Schema<"PromptModel">>(`${ROOT}/prompt`)).text;
}

export function importSets(text: string): Promise<ImportedSet[]> {
  return requestJson<ImportedSet[]>(`${ROOT}/import`, { method: "POST", body: jsonBody<"TextRequest">({ text }) });
}

export function previewMerge(setIds: number[]): Promise<MergePreview> {
  return requestJson<MergePreview>(`${ROOT}/merge/preview`, {
    method: "POST",
    body: jsonBody<"MergePreviewRequest">({ set_ids: setIds }),
  });
}

export async function mergeSets(setIds: number[], title: string): Promise<number> {
  const merged = await requestJson<Schema<"SetIdModel">>(`${ROOT}/merge`, {
    method: "POST",
    body: jsonBody<"MergeRequest">({ set_ids: setIds, title }),
  });
  return merged.set_id;
}

export function getCardSpeech(cardId: number): Promise<Schema<"SpeechModel">> {
  return requestJson<Schema<"SpeechModel">>(`${ROOT}/cards/${cardId}/speech`, { method: "POST" });
}

export function getGame(): Promise<Game | null> {
  return requestJson<Game | null>(`${ROOT}/game`);
}

export function startGame(mode: GameMode, setId: number): Promise<Game> {
  return requestJson<Game>(`${ROOT}/game`, {
    method: "POST",
    body: jsonBody<"StartGameRequest">({ mode, set_id: setId }),
  });
}

export function resumeGame(setId: number): Promise<Game> {
  return requestJson<Game>(`${ROOT}/game/resume/${setId}`, { method: "POST" });
}

export function startProblemWords(): Promise<Game> {
  return requestJson<Game>(`${ROOT}/game/problem-words`, { method: "POST" });
}

export function playAction(step: number, action: GameAction): Promise<Game> {
  return requestJson<Game>(`${ROOT}/game/actions`, {
    method: "POST",
    body: jsonBody<"ActionRequest">({ step, ...action }),
  });
}

export function pauseGame(step: number): Promise<unknown> {
  return requestJson(`${ROOT}/game/pause`, { method: "POST", body: jsonBody<"PauseRequest">({ step }) });
}

export function stopGame(): Promise<unknown> {
  return requestJson(`${ROOT}/game`, { method: "DELETE" });
}
