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
  retry: { ru: "Повторить", uk: "Повторити", en: "Retry" },
  portBusyTitle: { ru: "Порт ассистента занят", uk: "Порт асистента зайнятий", en: "The assistant's port is busy" },
  portBusyMessage: {
    ru:
      "Порт 8756 уже занят — скорее всего, работает другая копия ассистента (например, версия в Docker " +
      "или ещё одно окно программы). Закройте её и нажмите «Повторить». В Docker: docker compose stop в папке проекта.",
    uk:
      "Порт 8756 уже зайнятий — найімовірніше, працює інша копія асистента (наприклад, версія в Docker " +
      "або ще одне вікно програми). Закрийте її та натисніть «Повторити». У Docker: docker compose stop у теці проєкту.",
    en:
      "Port 8756 is already in use, most likely by another copy of the assistant (for example the Docker version " +
      "or another app window). Close it and press Retry. For Docker: run docker compose stop in the project folder.",
  },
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
