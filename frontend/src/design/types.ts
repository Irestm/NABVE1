import type { Phrase } from "../i18n";
import type { AssistantState } from "../types";
import type { ResolvedColorScheme } from "./colorScheme";

export type DesignId = "saas" | "sun" | "pixel" | "cloud_calm";

export interface DesignComponentProps {
  state: AssistantState;
}

export interface DesignDefinition {
  id: DesignId;
  name: Phrase;
  tagline: Phrase;
  description: Phrase;
  Component: (props: DesignComponentProps) => JSX.Element;
  Background?: (props: DesignComponentProps) => JSX.Element;
  colorScheme?: ResolvedColorScheme;
}
