import type { CSSProperties } from "react";
import { QuickPanel } from "../quickPanel/QuickPanel";
import { PAGES } from "../quickPanel/catalog";
import type { Page } from "../quickPanel/catalog";
import { useQuickPanel } from "../quickPanel/context";
import { SettingsPanel } from "./SettingsPanel";
import type { ColorSchemePreference } from "../design/colorScheme";
import type { DesignId } from "../design/types";
import "./Sidebar.css";
import { show, t } from "../i18n";

interface SidebarProps {
  activePage: Page;
  designId: DesignId;
  onDesignChange: (id: DesignId) => void;
  colorScheme: ColorSchemePreference;
  onColorSchemeChange: (preference: ColorSchemePreference) => void;
}

export function Sidebar({
  activePage,
  designId,
  onDesignChange,
  colorScheme,
  onColorSchemeChange,
}: SidebarProps): JSX.Element {
  const panel = useQuickPanel();
  return (
    <nav className="sidebar" aria-label={t("Разделы NABVE")}>
      <div className="sidebar__brand" aria-hidden="true">
        <span className="sidebar__brand-mark">N</span>
        <span className="sidebar__brand-name">NABVE</span>
      </div>
      <div className="sidebar__scroll">
        <div className="sidebar__items">
          {PAGES.map(({ id, page, color, Icon, ...item }) => (
            <button
              key={id}
              type="button"
              className={`sidebar__item${activePage === page ? " sidebar__item--active" : ""}`}
              style={{ "--item-accent": color } as CSSProperties}
              onClick={() => panel?.open(id)}
              aria-current={activePage === page}
            >
              <span className="sidebar__item-icon" aria-hidden="true">
                <Icon size={26} />
              </span>
              <span className="sidebar__item-label">{show(item.title)}</span>
            </button>
          ))}
        </div>
        <QuickPanel />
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
