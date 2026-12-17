export type DesktopLanguage = "ru" | "uk" | "en";

const MESSAGES = {
  cancel: { ru: "Отмена", uk: "Скасувати", en: "Cancel" },
  videoFiles: { ru: "Видео", uk: "Відео", en: "Video" },
  closeAnyway: { ru: "Всё равно закрыть", uk: "Усе одно закрити", en: "Close anyway" },
  recordingTitle: { ru: "Идёт запись встречи", uk: "Триває запис зустрічі", en: "A meeting is being recorded" },
  recordingMessage: {
    ru: "Сейчас записывается встреча. Если закрыть приложение сейчас, несохранённая часть записи будет потеряна.",
    uk: "Зараз записується зустріч. Якщо закрити застосунок зараз, незбережену частину запису буде втрачено.",
    en: "A meeting is being recorded. If you close the app now, the unsaved part of the recording will be lost.",
  },
  allow: { ru: "Разрешить", uk: "Дозволити", en: "Allow" },
  captureTitle: {
    ru: "Захват экрана и звука встречи",
    uk: "Захоплення екрана та звуку зустрічі",
    en: "Meeting screen and audio capture",
  },
  captureMessage: {
    ru:
      "Приложение запрашивает захват окна/экрана и системного звука для записи встречи. " +
      "Сохраняется только звук — изображение никуда не записывается и не передаётся. Разрешить?",
    uk:
      "Застосунок просить захопити вікно/екран і системний звук для запису зустрічі. " +
      "Зберігається лише звук — зображення нікуди не записується і не передається. Дозволити?",
    en:
      "The app asks to capture a window or the screen and the system audio to record the meeting. " +
      "Only the audio is saved; the picture is not recorded or sent anywhere. Allow it?",
  },
  trayShow: { ru: "Показать окно", uk: "Показати вікно", en: "Show window" },
  trayHide: { ru: "Скрыть окно", uk: "Сховати вікно", en: "Hide window" },
  trayOnTop: { ru: "Поверх всех окон", uk: "Поверх усіх вікон", en: "Always on top" },
  trayQuit: { ru: "Выход", uk: "Вихід", en: "Quit" },
} satisfies Record<string, Record<DesktopLanguage, string>>;

let current: DesktopLanguage = "ru";

export function isDesktopLanguage(value: unknown): value is DesktopLanguage {
  return value === "ru" || value === "uk" || value === "en";
}

export function setDesktopLanguage(language: DesktopLanguage): void {
  current = language;
}

export function message(key: keyof typeof MESSAGES): string {
  return MESSAGES[key][current];
}
