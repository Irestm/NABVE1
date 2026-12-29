import type { PrompterKey, PrompterKeys } from "../api/teleprompter";
import { t } from "../i18n";

type KeyInput = Pick<KeyboardEvent, "code" | "ctrlKey" | "altKey" | "shiftKey" | "metaKey">;

const MODIFIER_CODES = /^(Control|Shift|Alt|Meta)(Left|Right)$/;
const NAMES: Record<string, string> = {
  ArrowUp: "↑",
  ArrowDown: "↓",
  ArrowLeft: "←",
  ArrowRight: "→",
};

export function comboOf(event: KeyInput): string | null {
  if (!event.code || MODIFIER_CODES.test(event.code)) {
    return null;
  }
  const modifiers = [
    event.ctrlKey || event.metaKey ? "Ctrl" : "",
    event.altKey ? "Alt" : "",
    event.shiftKey ? "Shift" : "",
  ].filter(Boolean);
  return [...modifiers, event.code].join("+");
}

function partLabel(part: string): string {
  return part === "Space" ? t("Пробел") : (NAMES[part] ?? part.replace(/^(Key|Digit)/, ""));
}

export function comboLabel(combo: string): string {
  return combo.split("+").map(partLabel).join(" + ");
}

export function actionFor(combo: string, keys: PrompterKeys): PrompterKey | null {
  const names = Object.keys(keys) as PrompterKey[];
  return names.find((name) => keys[name] === combo) ?? null;
}

export function velocityFor(combo: string): number | null {
  const digit = /^Digit(\d)$/.exec(combo)?.[1];
  return digit === undefined ? null : Number(digit) || 10;
}
