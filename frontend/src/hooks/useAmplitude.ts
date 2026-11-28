import { useEffect, type RefObject } from "react";
import type { AssistantState } from "../types";
import { startFrameLoop } from "./frameLoop";
import { useMicAnalyser } from "./useMicAnalyser";
import { usePageActive } from "./usePageActive";
import { useSyntheticAnalyser } from "./useSyntheticAnalyser";

const IDLE_BASELINE: Partial<Record<AssistantState, number>> = {
  idle: 0.14,
  processing: 0.3,
  thinking: 0.34,
  error: 0.4,
  paused: 0.08,
  onboarding: 0.18,
};

export function useAmplitude(targetRef: RefObject<HTMLElement>, state: AssistantState): void {
  const pageActive = usePageActive();
  const listening = pageActive && (state === "listening" || state === "onboarding");
  const synthActive = pageActive && (state === "speaking" || state === "thinking" || state === "processing");

  const micAnalyserRef = useMicAnalyser(listening);
  const synthAnalyserRef = useSyntheticAnalyser(synthActive);

  useEffect(() => {
    const baseline = IDLE_BASELINE[state] ?? 0.14;
    const setAmplitude = (value: number): void => {
      targetRef.current?.style.setProperty("--amplitude", value.toFixed(3));
    };

    if (!listening && !synthActive) {
      setAmplitude(baseline);
      return;
    }

    const data = new Uint8Array(32);
    return startFrameLoop(() => {
      const analyser = listening ? micAnalyserRef.current : synthAnalyserRef.current;
      let amplitude = baseline;
      if (analyser) {
        analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i += 1) {
          sum += data[i];
        }
        amplitude = sum / data.length / 255;
      }
      setAmplitude(amplitude);
    });
  },[listening, synthActive, state, targetRef, micAnalyserRef, synthAnalyserRef]);
}
