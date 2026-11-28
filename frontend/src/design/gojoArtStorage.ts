const STORAGE_KEY = "gojoEasterEggArt";

export function readGojoArt(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch (error) {
    console.error("Failed to read the stored Gojo easter-egg art:", error);
    return null;
  }
}
