import { Cpu, Dumbbell, GraduationCap, MessageCircle, Plug, ScrollText, Terminal } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";
import type { CollapsibleCardAccent } from "./CollapsibleCard";
import { SettingsPanel } from "./SettingsPanel";
import type { ColorSchemePreference } from "../design/colorScheme";
import type { DesignId } from "../design/types";
import "./Sidebar.css";
import { phrase, t } from "../i18n";
import type { Phrase } from "../i18n";

export type Page = "assistant" | "commands" | "fitness" | "learning" | "teleprompter" | "integrations" | "providers";

const ACCENT_VARS: Record<CollapsibleCardAccent, string> = {
  blue: "var(--accent-blue)",
  purple: "var(--accent-purple)",
  amber: "var(--accent-amber)",
  green: "var(--accent-green)",
  red: "var(--accent-red)",
  cyan: "var(--glow-listening)",
};

interface SidebarItem {
  id: Page;
  label: Phrase;
  icon: ReactNode;
  accent: CollapsibleCardAccent;
}

const ITEMS: SidebarItem[] = [
  { id: "assistant", label: phrase("Ассистент"), icon: <MessageCircle size={26} />, accent: "blue" },
  { id: "commands", label: phrase("Системные команды"), icon: <Terminal size={26} />, accent: "purple" },
  { id: "fitness", label: phrase("Фитнес"), icon: <Dumbbell size={26} />, accent: "green" },
  { id: "learning", label: phrase("Обучение"), icon: <GraduationCap size={26} />, accent: "blue" },
  { id: "teleprompter", label: phrase("Суфлёр"), icon: <ScrollText size={26} />, accent: "purple" },
  { id: "integrations", label: phrase("Интеграции"), icon: <Plug size={26} />, accent: "red" },
  { id: "providers", label: phrase("Провайдеры ИИ"), icon: <Cpu size={26} />, accent: "amber" },
];

interface SidebarProps {
  activePage: Page;
  onSelect: (page: Page) => void;
  designId: DesignId;
  onDesignChange: (id: DesignId) => void;
  colorScheme: ColorSchemePreference;
  onColorSchemeChange: (preference: ColorSchemePreference) => void;
}

export function Sidebar({
  activePage,
  onSelect,
  designId,
  onDesignChange,
  colorScheme,
  onColorSchemeChange,
}: SidebarProps): JSX.Element {
  return (
    <nav className="sidebar" aria-label={t("Разделы NABVE")}>
      <div className="sidebar__brand" aria-hidden="true">
        <span className="sidebar__brand-mark">N</span>
        <span className="sidebar__brand-name">NABVE</span>
      </div>
      <div className="sidebar__items">
        {ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`sidebar__item${activePage === item.id ? " sidebar__item--active" : ""}`}
            style={{ "--item-accent": ACCENT_VARS[item.accent] } as CSSProperties}
            onClick={() => onSelect(item.id)}
            aria-current={activePage === item.id}
          >
            <span className="sidebar__item-icon" aria-hidden="true">
              {item.icon}
            </span>
            <span className="sidebar__item-label">{t(item.label)}</span>
          </button>
        ))}
      </div>

      <div className="sidebar__footer">
        <SettingsPanel
          designId={designId}
          onDesignChange={onDesignChange}
          colorScheme={colorScheme}
          onColorSchemeChange={onColorSchemeChange}
        />
      </div>
    </nav>
  );
}
