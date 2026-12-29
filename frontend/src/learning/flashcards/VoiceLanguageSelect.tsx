import { t } from "../../i18n";
import { voiceLanguageLabel } from "./voiceLanguages";

interface VoiceLanguageSelectProps {
  value: string | null;
  languages: string[];
  disabled?: boolean;
  onChange: (lang: string | null) => void;
}

export function VoiceLanguageSelect({ value, languages, disabled, onChange }: VoiceLanguageSelectProps): JSX.Element {
  const known = value === null || languages.includes(value) ? languages : [value, ...languages];
  return (
    <label className="ql-field">
      <span className="ql-field__label">{t("Язык озвучки")}</span>
      <select
        className="ql-input ql-select"
        value={value ?? ""}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value || null)}
      >
        <option value="">{voiceLanguageLabel(null)}</option>
        {known.map((code) => (
          <option key={code} value={code}>
            {voiceLanguageLabel(code)}
          </option>
        ))}
      </select>
    </label>
  );
}
