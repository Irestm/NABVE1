import { useState } from "react";
import type { Direction, LearnMode, LearnSettings } from "../../api/english";
import { Dialog } from "./Dialog";
import { phrase, t } from "../../i18n";
import type { Phrase } from "../../i18n";

interface LearnSettingsDialogProps {
  settings: LearnSettings;
  onSave: (settings: LearnSettings) => void;
  onClose: () => void;
}

const DIRECTIONS: { value: Direction; label: string }[] = [
  { value: "en_ru", label: "EN → RU" },
  { value: "ru_en", label: "RU → EN" },
];

const MODES: { value: LearnMode; label: Phrase; hint: Phrase }[] = [
  { value: "mixed", label: phrase("Смешанный"), hint: phrase("Сначала выбор из вариантов, потом ввод") },
  { value: "choice", label: phrase("Только выбор"), hint: phrase("4 варианта ответа") },
  { value: "input", label: phrase("Только ввод"), hint: phrase("Пишете перевод сами") },
];

export function LearnSettingsDialog({ settings, onSave, onClose }: LearnSettingsDialogProps): JSX.Element {
  const [draft, setDraft] = useState<LearnSettings>(settings);

  return (
    <Dialog title={t("Настройки заучивания")} onClose={onClose}>
      <label className="ql-toggle-row">
        <span>
          <span className="ql-toggle-row__title">{t("Перемешивать карточки")}</span>
        </span>
        <input
          type="checkbox"
          className="ql-switch"
          checked={draft.shuffle}
          onChange={(event) => setDraft({ ...draft, shuffle: event.target.checked })}
        />
      </label>

      <fieldset className="ql-fieldset">
        <legend className="ql-toggle-row__title">{t("Показывать реплику из серии")}</legend>
        <label className="ql-toggle-row">
          <span className="ql-toggle-row__title">{t("Для выражений")}</span>
          <input
            type="checkbox"
            className="ql-switch"
            checked={draft.contextForExpressions}
            onChange={(event) => setDraft({ ...draft, contextForExpressions: event.target.checked })}
          />
        </label>
        <label className="ql-toggle-row">
          <span className="ql-toggle-row__title">{t("Для слов")}</span>
          <input
            type="checkbox"
            className="ql-switch"
            checked={draft.contextForWords}
            onChange={(event) => setDraft({ ...draft, contextForWords: event.target.checked })}
          />
        </label>
      </fieldset>

      <fieldset className="ql-fieldset">
        <legend className="ql-toggle-row__title">{t("Направление")}</legend>
        <div className="ql-segmented">
          {DIRECTIONS.map((item) => (
            <button
              key={item.value}
              type="button"
              className={draft.direction === item.value ? "ql-segmented__item ql-segmented__item--active" : "ql-segmented__item"}
              aria-pressed={draft.direction === item.value}
              onClick={() => setDraft({ ...draft, direction: item.value })}
            >
              {item.label}
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset className="ql-fieldset">
        <legend className="ql-toggle-row__title">{t("Типы заданий")}</legend>
        {MODES.map((item) => (
          <label key={item.value} className="ql-radio">
            <input
              type="radio"
              name="learn-mode"
              checked={draft.mode === item.value}
              onChange={() => setDraft({ ...draft, mode: item.value })}
            />
            <span>
              <span className="ql-toggle-row__title">{t(item.label)}</span>
              <span className="ql-muted ql-radio__hint">{t(item.hint)}</span>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="ql-row ql-row--end">
        <button type="button" className="ql-button ql-button--ghost" onClick={onClose}>
          {t("Отмена")}
        </button>
        <button type="button" className="ql-button ql-button--primary" onClick={() => onSave(draft)}>
          {t("Сохранить")}
        </button>
      </div>
    </Dialog>
  );
}
