import { useState } from "react";
import { getImageRequest } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import "./BoardGameImageModal.css";
import { t } from "../i18n";

const POLL_INTERVAL_MS = 1500;

export function BoardGameImageModal(): JSX.Element | null {
  const [svg, setSvg] = useState<string | null>(null);

  async function poll(): Promise<void> {
    try {
      const response = await getImageRequest();
      if (response.svg) {
        setSvg(response.svg);
      }
    } catch (error) {
      console.error("Failed to poll /api/ui/image_request:", error);
    }
  }

  usePolling(poll, POLL_INTERVAL_MS);

  if (!svg) {
    return null;
  }

  return (
    <div className="board-game-overlay">
      <div className="board-game-overlay__backdrop" onClick={() => setSvg(null)} />
      <div className="board-game-panel">
        <button
          type="button"
          className="board-game-panel__close"
          onClick={() => setSvg(null)}
          aria-label={t("Закрыть")}
        >
          ✕
        </button>
        <div className="board-game-panel__board" dangerouslySetInnerHTML={{ __html: svg }} />
      </div>
    </div>
  );
}
