import type { AssistantState } from "../types";
import { getDesign } from "./registry";
import type { DesignId } from "./types";
import "./ThemeBackdrop.css";

interface ThemeBackdropProps {
  state: AssistantState;
  designId: DesignId;
}

export function ThemeBackdrop({ state, designId }: ThemeBackdropProps): JSX.Element | null {
  const design = getDesign(designId);
  const Background = design.Background;
  if (!Background) {
    return null;
  }

  return (
    <div className="theme-backdrop" aria-hidden="true">
      <Background state={state} />
    </div>
  );
}
