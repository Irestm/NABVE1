import { useEffect, useRef, useState } from "react";
import { transcribeAudio } from "../api/client";
import { t } from "../i18n";
import { useOneShotRecording } from "./useOneShotRecording";
import type { OneShotRecording } from "./useOneShotRecording";

export function useOneShotVoiceInput(
  onResult: (text: string) => void,
  language?: string | null,
): OneShotRecording {
  const [failure, setFailure] = useState("");
  const mountedRef = useRef<boolean>(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const { recording, error, start } = useOneShotRecording((audio) => {
    transcribeAudio(audio, "input.webm", language)
      .then((text) => {
        if (mountedRef.current && text.trim()) {
          onResult(text.trim());
        }
      })
      .catch((err) => {
        console.error("Failed to transcribe one-shot voice input:", err);
        if (mountedRef.current) {
          setFailure(t("Не удалось распознать речь."));
        }
      });
  });

  function startFresh(): void {
    setFailure("");
    start();
  }

  return { recording, error: error || failure, start: startFresh };
}
