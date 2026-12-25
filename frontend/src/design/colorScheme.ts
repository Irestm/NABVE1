import { useEffect, useState } from "react";
import { phrase } from "../i18n";
import type { Phrase } from "../i18n";

export type ColorSchemePreference = "system" | "dark" | "light";
export type ResolvedColorScheme = "dark" | "light";

export const COLOR_SCHEME_STORAGE_KEY = "assistantColorScheme";

export const COLOR_SCHEME_OPTIONS: ReadonlyArray<{ id: ColorSchemePreference; label: Phrase }> = [
  { id: "system", label: phrase("Как в системе") },
  { id: "dark", label: phrase("Тёмная") },
  { id: "light", label: phrase("Светлая") },
];

const LIGHT_QUERY = "(prefers-color-scheme: light)";

function isPreference(value: string | null): value is ColorSchemePreference {
  return value === "system" || value === "dark" || value === "light";
}

export function readStoredColorScheme(): ColorSchemePreference {
  try {
    const stored = window.localStorage.getItem(COLOR_SCHEME_STORAGE_KEY);
    return isPreference(stored) ? stored : "system";
  } catch (error) {
    console.error("Failed to read the stored color scheme from localStorage:", error);
    return "system";
  }
}

function systemScheme(): ResolvedColorScheme {
  if (typeof window.matchMedia !== "function") {
    return "dark";
  }
  return window.matchMedia(LIGHT_QUERY).matches ? "light" : "dark";
}

export function useColorScheme(
  forced?: ResolvedColorScheme,
): [ColorSchemePreference, (preference: ColorSchemePreference) => void] {
  const [preference, setPreference] = useState<ColorSchemePreference>(readStoredColorScheme);
  const [system, setSystem] = useState<ResolvedColorScheme>(systemScheme);

  useEffect(() => {
    if (typeof window.matchMedia !== "function") {
      return undefined;
    }
    const query = window.matchMedia(LIGHT_QUERY);
    const onChange = (): void => setSystem(query.matches ? "light" : "dark");
    query.addEventListener("change", onChange);
    return () => query.removeEventListener("change", onChange);
  }, []);

  const resolved: ResolvedColorScheme = forced ?? (preference === "system" ? system : preference);

  useEffect(() => {
    document.documentElement.setAttribute("data-color-scheme", resolved);
    return () => document.documentElement.removeAttribute("data-color-scheme");
  }, [resolved]);

  function update(next: ColorSchemePreference): void {
    setPreference(next);
    try {
      window.localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, next);
    } catch (error) {
      console.error("Failed to persist the color scheme to localStorage:", error);
    }
  }

  return [preference, update];
}
