import type { Phrase } from "../i18n";
import type { AssistantState } from "../types";

export type DesignId = "standard" | "sun" | "clown" | "cloud_green" | "pixel" | "eye" | "cloud_calm";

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
}
