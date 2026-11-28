import { useRef } from "react";
import type { AssistantState } from "../types";
import { useAmplitude } from "../hooks/useAmplitude";
import { getDesign } from "./registry";
import type { DesignId } from "./types";
import "./AssistantAvatar.css";

interface AssistantAvatarProps {
  state: AssistantState;
  designId: DesignId;
}

export function AssistantAvatar({ state, designId }: AssistantAvatarProps): JSX.Element {
  const containerRef = useRef<HTMLDivElement>(null);
  useAmplitude(containerRef, state);

  const design = getDesign(designId);
  const Component = design.Component;

  return (
    <div ref={containerRef} className="assistant-avatar">
      <Component state={state} />
    </div>
  );
}
