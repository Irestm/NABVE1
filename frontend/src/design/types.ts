import type { AssistantState } from "../types";

export type DesignId = "standard" | "sun" | "clown" | "cloud_green" | "pixel" | "eye" | "cloud_calm";

export interface DesignComponentProps {
  state: AssistantState;
}

export interface DesignDefinition {
  id: DesignId;
  name: string;
  tagline: string;
  description: string;
  Component: (props: DesignComponentProps) => JSX.Element;
  Background?: (props: DesignComponentProps) => JSX.Element;
}
