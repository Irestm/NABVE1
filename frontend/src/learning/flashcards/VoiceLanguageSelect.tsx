import { useId } from "react";
import { t } from "../../i18n";
import { voiceLanguageLabel } from "./voiceLanguages";

interface VoiceLanguageSelectProps {
  value: string | null;
  languages: string[];
  disabled?: boolean;
  onChange: (lang: string | null) => void;
}

const LOCAL_VOICES: ReadonlySet<string> = new Set(["ru", "uk", "en"]);

export function VoiceLanguageSelect({ value, languages, disabled, onChange }: VoiceLanguageSelectProps): JSX.Element {
  const noteId = useId();
  const known = value === null || languages.includes(value) ? languages : [value, ...languages];
  return (
    <label className="ql-field">
      <span className="ql-field__label">{t("Язык озвучки")}</span>
      <select
        className="ql-input"
        value={value ?? ""}
        disabled={disabled}
        aria-label={t("Язык озвучки")}
        aria-describedby={noteId}
        onChange={(event) => onChange(event.target.value || null)}
      >
        <option value="">{voiceLanguageLabel(null)}</option>
        {known.map((code) => (
          <option key={code} value={code}>
            {voiceLanguageLabel(code)}
          </option>
        ))}
      </select>
      {(value === null || !LOCAL_VOICES.has(value)) && (
        <span id={noteId} className="ql-muted">
          {t("Немецкие, французские и другие слова озвучивает Google: слово отправляется на его сервер. Русский, украинский и английский звучат на вашем компьютере.")}
        </span>
      )}
    </label>
  );
}
