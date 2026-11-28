import { useEffect, useRef, type MutableRefObject } from "react";

export function useSyntheticAnalyser(active: boolean): MutableRefObject<AnalyserNode | null> {
  const analyserRef = useRef<AnalyserNode | null>(null);

  useEffect(() => {
    if (!active) {
      return;
    }

    const context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 64;
    analyser.smoothingTimeConstant = 0.6;

    const oscillatorLow = context.createOscillator();
    oscillatorLow.type = "sawtooth";
    oscillatorLow.frequency.value = 120;
    const oscillatorHigh = context.createOscillator();
    oscillatorHigh.type = "square";
    oscillatorHigh.frequency.value = 340;

    const envelope = context.createGain();
    envelope.gain.value = 0;
    const silentOutput = context.createGain();
    silentOutput.gain.value = 0;

    oscillatorLow.connect(envelope);
    oscillatorHigh.connect(envelope);
    envelope.connect(analyser);
    analyser.connect(silentOutput);
    silentOutput.connect(context.destination);

    oscillatorLow.start();
    oscillatorHigh.start();

    let cancelled = false;
    let timeoutId: number;

    function modulate(): void {
      if (cancelled) {
        return;
      }
      const level = 0.12 + Math.random() * 0.4;
      envelope.gain.setTargetAtTime(level, context.currentTime, 0.05);
      timeoutId = window.setTimeout(modulate, 80 + Math.random() * 90);
    }
    modulate();

    analyserRef.current = analyser;

    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
      oscillatorLow.stop();
      oscillatorHigh.stop();
      void context.close();
      analyserRef.current = null;
    };
  }, [active]);

  return analyserRef;
}
