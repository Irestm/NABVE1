import { interfaceLanguage } from "./language";
import { commonPhrases } from "./phrases/common";
import { designPhrases } from "./phrases/design";
import { fitnessPhrases } from "./phrases/fitness";
import { gamesPhrases } from "./phrases/games";
import { gesturesPhrases } from "./phrases/gestures";
import { integrationsPhrases } from "./phrases/integrations";
import { learningPhrases } from "./phrases/learning";
import { settingsPhrases } from "./phrases/settings";

export { interfaceLocale, INTERFACE_LANGUAGES, setInterfaceLanguage, useInterfaceLanguage } from "./language";
export type { InterfaceLanguage } from "./types";

export const PHRASES = {
  ...commonPhrases,
  ...designPhrases,
  ...fitnessPhrases,
  ...gamesPhrases,
  ...gesturesPhrases,
  ...integrationsPhrases,
  ...learningPhrases,
  ...settingsPhrases,
};

type PhraseKey = keyof typeof PHRASES;

type Placeholders<Text extends string> = Text extends `${string}{${infer Name}}${infer Rest}`
  ? Name | Placeholders<Rest>
  : never;

type Params<Text extends string> = [Placeholders<Text>] extends [never]
  ? []
  : [params: Record<Placeholders<Text>, string | number>];

export interface Phrase {
  readonly key: PhraseKey;
}

export function phrase<Key extends PhraseKey>(key: [Placeholders<Key>] extends [never] ? Key : never): Phrase {
  return { key };
}

function translate(key: PhraseKey, params?: Record<string, string | number>): string {
  const language = interfaceLanguage();
  const text: string = language === "ru" ? key : PHRASES[key][language === "uk" ? 0 : 1];
  return params ? text.replace(/\{(\w+)\}/g, (whole, name: string) => String(params[name] ?? whole)) : text;
}

export function t(phrase: Phrase): string;
export function t<Key extends PhraseKey>(key: Key, ...params: Params<Key>): string;
export function t(target: Phrase | PhraseKey, params?: Record<string, string | number>): string {
  return typeof target === "string" ? translate(target, params) : translate(target.key);
}

export function pluralIndex(count: number): 0 | 1 | 2 {
  if (interfaceLanguage() === "en") {
    return count === 1 ? 0 : 2;
  }
  const lastTwo = Math.abs(count) % 100;
  const last = lastTwo % 10;
  if (last === 1 && lastTwo !== 11) {
    return 0;
  }
  return last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14) ? 1 : 2;
}

export function show(text: Phrase | string): string {
  return typeof text === "string" ? text : t(text);
}
