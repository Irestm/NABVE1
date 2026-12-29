import { interfaceLanguage } from "./language";
import { commonPhrases } from "./phrases/common";
import { designPhrases } from "./phrases/design";
import { fitnessPhrases } from "./phrases/fitness";
import { gamesPhrases } from "./phrases/games";
import { gesturesPhrases } from "./phrases/gestures";
import { integrationsPhrases } from "./phrases/integrations";
import { learningPhrases } from "./phrases/learning";
import { onboardingPhrases } from "./phrases/onboarding";
import { quickPanelPhrases } from "./phrases/quickPanel";
import { serverPhrases } from "./phrases/server";
import { settingsPhrases } from "./phrases/settings";
import { teleprompterPhrases } from "./phrases/teleprompter";

export { interfaceLanguage, interfaceLocale, INTERFACE_LANGUAGES, setInterfaceLanguage, useInterfaceLanguage } from "./language";
export type { InterfaceLanguage } from "./types";

export const PHRASES = {
  ...commonPhrases,
  ...designPhrases,
  ...fitnessPhrases,
  ...gamesPhrases,
  ...gesturesPhrases,
  ...integrationsPhrases,
  ...learningPhrases,
  ...teleprompterPhrases,
  ...onboardingPhrases,
  ...quickPanelPhrases,
  ...serverPhrases,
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

function isPhraseKey(text: string): text is PhraseKey {
  return Object.hasOwn(PHRASES, text);
}

interface ServerTemplate {
  key: PhraseKey;
  names: string[];
  pattern: RegExp;
}

function toServerTemplate(key: PhraseKey): ServerTemplate {
  const parts = key.split(/\{(\w+)\}/);
  const source = parts
    .map((part, index) => (index % 2 === 1 ? "(.*?)" : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))
    .join("");
  return { key, names: parts.filter((_, index) => index % 2 === 1), pattern: new RegExp(`^${source}$`, "s") };
}

const SERVER_TEMPLATES: ServerTemplate[] = (Object.keys(serverPhrases) as (keyof typeof serverPhrases)[])
  .filter((key) => key.includes("{"))
  .map(toServerTemplate);

export function serverText(text: string): string {
  if (interfaceLanguage() === "ru" || !text) {
    return text;
  }
  if (isPhraseKey(text)) {
    return translate(text);
  }
  for (const { key, names, pattern } of SERVER_TEMPLATES) {
    const values = pattern.exec(text)?.slice(1);
    if (values) {
      return translate(key, Object.fromEntries(names.map((name, index) => [name, serverText(values[index] ?? "")])));
    }
  }
  return text;
}
