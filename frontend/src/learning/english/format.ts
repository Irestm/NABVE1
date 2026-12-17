import { pluralIndex, t } from "../../i18n";

export function countLabel(count: number, one: string, few: string, many: string): string {
  return `${count} ${[one, few, many][pluralIndex(count)]}`;
}

export function wordsLabel(count: number): string {
  return countLabel(count, t("слово"), t("слова"), t("слов"));
}

export function phrasesLabel(count: number): string {
  return countLabel(count, t("фраза"), t("фразы"), t("фраз"));
}

export function formatTime(ms: number): string {
  const total = Math.floor(ms / 1000);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const pad = (value: number): string => String(value).padStart(2, "0");
  return hours > 0 ? `${hours}:${pad(minutes)}:${pad(seconds)}` : `${minutes}:${pad(seconds)}`;
}
