import { phrase, t } from "../../i18n";
import type { Phrase } from "../../i18n";

const LABELS: Record<string, Phrase> = {
  en: phrase("Английский"),
  sk: phrase("Словацкий"),
  cs: phrase("Чешский"),
  pl: phrase("Польский"),
  de: phrase("Немецкий"),
  fr: phrase("Французский"),
  es: phrase("Испанский"),
  it: phrase("Итальянский"),
  uk: phrase("Украинский"),
  ru: phrase("Русский"),
};

export function voiceLanguageLabel(code: string | null): string {
  if (code === null) {
    return t("Определять по слову");
  }
  const label = LABELS[code];
  return label ? t(label) : code;
}
