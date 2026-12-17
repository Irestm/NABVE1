import { requestForm, requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type Direction = NonNullable<Schema<"SessionStartBody">["direction"]>;
export type LearnMode = NonNullable<Schema<"SessionStartBody">["mode"]>;
export type EpisodeSource = EnglishEpisode["source"];
export type CefrLevel = ModuleSettings["user_level"];
export type StoredLevel = LevelFilter["levels"][number];
export type ItemKind = EnglishCard["kind"];
export type TitleKind = EnglishTitle["kind"];
export type MweMode = LevelFilter["mwe_mode"];
export type EnglishEpisode = Schema<"EpisodeModel">;
export type EnglishTitle = Schema<"TitleModel">;
export type EnglishLibrary = Schema<"LibraryResponse">;
export type EnglishCard = Schema<"CardModel">;
export type CardJob = Schema<"JobModel">;
export type ImportedEpisode = Schema<"ImportResponse">;
export type ShowOption = Schema<"ShowOptionModel">;
export type NeedsInput = Schema<"NeedsInputModel">;
export type LinkImportResult = Schema<"LinkImportResponse">;
export type LinkImportRequest = Schema<"LinkImportBody">;

export interface SrtUpload {
  title: string;
  kind: TitleKind;
  season?: number;
  episode?: number;
  year?: number;
  splitMovie?: boolean;
  partMinutes?: number;
}

export type LevelFilter = Schema<"FilterModel">;
export type FilterScope = LevelFilterView["source"];
export type LevelFilterView = Schema<"FilterViewModel">;
export type ModuleSettings = Schema<"ModuleSettingsModel">;
export type ReanalyzeResult = Schema<"ReanalyzeModel">;
export type CredentialsStatus = Schema<"CredentialsStatusModel">;
export type CredentialsUpdate = Schema<"CredentialsUpdate">;

export interface LearnSettings {
  shuffle: boolean;
  direction: Direction;
  mode: LearnMode;
  contextForWords: boolean;
  contextForExpressions: boolean;
}

export type LearnSession = Schema<"SessionModel">;
export type AnswerResult = Schema<"AnswerModel">;
export type SessionSummary = Schema<"SummaryModel">;

export function getLibrary(): Promise<EnglishLibrary> {
  return requestJson<EnglishLibrary>("/api/english/library");
}

export function importFromLink(request: LinkImportRequest): Promise<LinkImportResult> {
  return requestJson<LinkImportResult>("/api/english/import", { method: "POST", body: jsonBody<"LinkImportBody">(request) });
}

export function importSrt(upload: SrtUpload, file: File): Promise<ImportedEpisode> {
  const form = new FormData();
  form.append("series_title", upload.title);
  form.append("kind", upload.kind);
  if (upload.season !== undefined) {
    form.append("season", String(upload.season));
  }
  if (upload.episode !== undefined) {
    form.append("episode", String(upload.episode));
  }
  if (upload.year !== undefined) {
    form.append("year", String(upload.year));
  }
  if (upload.splitMovie !== undefined) {
    form.append("split_movie", String(upload.splitMovie));
  }
  if (upload.partMinutes !== undefined) {
    form.append("part_minutes", String(upload.partMinutes));
  }
  form.append("file", file, file.name);
  return requestForm<ImportedEpisode>("/api/english/import/srt", form);
}

export function getEpisodeCards(episodeId: number, includeArchived = false): Promise<EnglishCard[]> {
  const query = includeArchived ? "?include_archived=true" : "";
  return requestJson<EnglishCard[]>(`/api/english/episodes/${episodeId}/cards${query}`);
}

export function startCardGeneration(episodeId: number): Promise<CardJob> {
  return requestJson<CardJob>(`/api/english/episodes/${episodeId}/cards`, { method: "POST" });
}

export function getJob(jobId: number): Promise<CardJob> {
  return requestJson<CardJob>(`/api/english/jobs/${jobId}`);
}

export async function deleteCard(cardId: number): Promise<void> {
  await requestJson<Schema<"DeletedModel">>(`/api/english/cards/${cardId}`, { method: "DELETE" });
}

export function getCredentialsStatus(): Promise<CredentialsStatus> {
  return requestJson<CredentialsStatus>("/api/english/credentials");
}

export function updateCredentials(update: CredentialsUpdate): Promise<CredentialsStatus> {
  return requestJson<CredentialsStatus>("/api/english/credentials", { method: "PUT", body: jsonBody<"CredentialsUpdate">(update) });
}

export function startSession(episodeId: number, settings: LearnSettings): Promise<LearnSession> {
  return requestJson<LearnSession>(`/api/english/episodes/${episodeId}/sessions`, {
    method: "POST",
    body: jsonBody<"SessionStartBody">(settings),
  });
}

export function sendAnswer(
  sessionId: number,
  cardId: number,
  mode: "choice" | "input",
  answer: string,
): Promise<AnswerResult> {
  return requestJson<AnswerResult>(`/api/english/sessions/${sessionId}/answers`, {
    method: "POST",
    body: jsonBody<"AnswerBody">({ card_id: cardId, mode, answer }),
  });
}

export function finishSession(sessionId: number): Promise<SessionSummary> {
  return requestJson<SessionSummary>(`/api/english/sessions/${sessionId}/finish`, { method: "POST" });
}

export type ListeningQuestion = Schema<"ListeningQuestionModel">;
export type ListeningQuiz = Schema<"ListeningQuizModel">;
export type ListeningClip = Schema<"ClipModel">;

export function getListeningQuiz(episodeId: number): Promise<ListeningQuiz> {
  return requestJson<ListeningQuiz>(`/api/english/episodes/${episodeId}/listening`);
}

export function createListeningQuiz(episodeId: number, videoPath: string): Promise<ListeningQuiz> {
  return requestJson<ListeningQuiz>(`/api/english/episodes/${episodeId}/listening`, {
    method: "POST",
    body: jsonBody<"ListeningStartBody">({ video_path: videoPath }),
  });
}

export function getListeningClip(episodeId: number, cueIndex: number): Promise<ListeningClip> {
  return requestJson<ListeningClip>(`/api/english/episodes/${episodeId}/listening/clips/${cueIndex}`);
}

function scopeQuery(scope: FilterScope, scopeId?: number): string {
  return scope === "global" || scopeId === undefined ? `/api/english/filters/${scope}` : `/api/english/filters/${scope}?scope_id=${scopeId}`;
}

export function getLevelFilter(scope: FilterScope, scopeId?: number): Promise<LevelFilterView> {
  return requestJson<LevelFilterView>(scopeQuery(scope, scopeId));
}

export function saveLevelFilter(scope: FilterScope, filter: LevelFilter, scopeId?: number): Promise<LevelFilterView> {
  return requestJson<LevelFilterView>(scopeQuery(scope, scopeId), { method: "PUT", body: jsonBody<"FilterModel">(filter) });
}

export function resetLevelFilter(scope: FilterScope, scopeId?: number): Promise<LevelFilterView> {
  return requestJson<LevelFilterView>(scopeQuery(scope, scopeId), { method: "DELETE" });
}

export function getModuleSettings(): Promise<ModuleSettings> {
  return requestJson<ModuleSettings>("/api/english/settings");
}

export function saveModuleSettings(update: Schema<"ModuleSettingsUpdate">): Promise<ModuleSettings> {
  return requestJson<ModuleSettings>("/api/english/settings", { method: "PUT", body: jsonBody<"ModuleSettingsUpdate">(update) });
}

export function reanalyzeEpisode(episodeId: number): Promise<ReanalyzeResult> {
  return requestJson<ReanalyzeResult>(`/api/english/episodes/${episodeId}/reanalyze`, { method: "POST" });
}

export function reanalyzeLibrary(): Promise<Schema<"ReanalyzeAllModel">> {
  return requestJson<Schema<"ReanalyzeAllModel">>("/api/english/reanalyze", { method: "POST" });
}

export interface DifficultyResult {
  title: string;
  kind: string;
  year: number | null;
  title_id: number | null;
  episodes_analyzed: number;
  coverage: number;
  verdict: "Подходит" | "Подходит с усилием" | "Пока рано";
  user_level: string;
  words_per_minute: number;
  above_level_count: number;
  examples: string[];
  distribution: Record<string, number>;
  factors: string[];
  small_sample: boolean;
  has_cards: boolean;
}

export interface AnalysisOffer {
  title: string;
  year: number | null;
  kind: string;
}

export type AnalyzeResult = Schema<"AnalyzeResult">;
export type AboveLevelWord = Schema<"AboveLevelWord">;

export function analyzeTitle(offer: AnalysisOffer): Promise<AnalyzeResult> {
  return requestJson<AnalyzeResult>("/api/english/assistant/analyze", { method: "POST", body: jsonBody<"AnalyzeBody">(offer) });
}

export function generateTitleCards(titleId: number): Promise<Schema<"GenerateResult">> {
  return requestJson<Schema<"GenerateResult">>(`/api/english/assistant/titles/${titleId}/generate`, { method: "POST" });
}

export function wordsAboveLevel(titleId: number): Promise<AboveLevelWord[]> {
  return requestJson<AboveLevelWord[]>(`/api/english/assistant/titles/${titleId}/above-level`);
}
