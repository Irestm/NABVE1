import { useSyncExternalStore } from "react";
import type { InterfaceLanguage } from "./types";

export const INTERFACE_LANGUAGES: readonly { code: InterfaceLanguage; label: string }[] = [
  { code: "ru", label: "Русский" },
  { code: "uk", label: "Українська" },
  { code: "en", label: "English" },
];

const STORAGE_KEY = "nabveInterfaceLanguage";
const DEFAULT_LANGUAGE: InterfaceLanguage = "ru";
const LOCALES: Record<InterfaceLanguage, string> = { ru: "ru-RU", uk: "uk-UA", en: "en-GB" };

const listeners = new Set<() => void>();

function readStoredLanguage(): InterfaceLanguage {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return INTERFACE_LANGUAGES.find(({ code }) => code === stored)?.code ?? DEFAULT_LANGUAGE;
  } catch (error) {
    console.error("Failed to read the interface language from localStorage:", error);
    return DEFAULT_LANGUAGE;
  }
}

function announceLanguage(language: InterfaceLanguage): void {
  document.documentElement.lang = language;
  window.assistantAPI?.setInterfaceLanguage?.(language);
}

let current: InterfaceLanguage = readStoredLanguage();
announceLanguage(current);

export function interfaceLanguage(): InterfaceLanguage {
  return current;
}

export function interfaceLocale(): string {
  return LOCALES[current];
}

export function setInterfaceLanguage(language: InterfaceLanguage): void {
  if (language === current) {
    return;
  }
  current = language;
  try {
    window.localStorage.setItem(STORAGE_KEY, language);
  } catch (error) {
    console.error("Failed to persist the interface language to localStorage:", error);
  }
  announceLanguage(language);
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useInterfaceLanguage(): InterfaceLanguage {
  return useSyncExternalStore(subscribe, interfaceLanguage);
}
