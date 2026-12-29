import type { PrompterSettings, Script } from "../api/teleprompter";
import type { Status } from "./engine";
import type { StageSize } from "./PrompterStage";

export interface PrompterDisplay {
  id: number;
  label: string;
  width: number;
  height: number;
  primary: boolean;
}

export interface PrompterCopy {
  displayId: number;
  mirror: boolean;
}

export interface OpenPrompterOptions {
  scriptId: number;
  displayId: number | null;
  fullscreen: boolean;
  alwaysOnTop: boolean;
  copies: PrompterCopy[];
}

export type RemoteCommand = "toggle" | "restart" | "close";

export type PrompterMessage =
  | { type: "settings"; settings: PrompterSettings }
  | { type: "script"; script: Script }
  | { type: "frame"; scriptId: number; offset: number; size: StageSize; status: Status }
  | { type: "command"; command: RemoteCommand }
  | { type: "closed" };

export interface PrompterDesktopAPI {
  displays: () => Promise<PrompterDisplay[]>;
  open: (options: OpenPrompterOptions) => Promise<boolean>;
  close: () => void;
  toggleFullscreen: () => void;
  resize: (size: StageSize) => void;
  send: (message: PrompterMessage) => void;
  onMessage: (callback: (message: PrompterMessage) => void) => () => void;
}

export function prompterDesktop(): PrompterDesktopAPI | undefined {
  return window.assistantAPI?.teleprompter;
}
