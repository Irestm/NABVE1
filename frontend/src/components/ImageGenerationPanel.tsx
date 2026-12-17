import { useCallback, useRef, useState } from "react";
import {
  deleteGeneratedImage,
  fetchGeneratedImageBlob,
  getGeneratedImageFileUrl,
  listGeneratedImages,
} from "../api/client";
import type { GeneratedImage } from "../types";
import { usePolling } from "../hooks/usePolling";
import { ImageLightbox } from "./ImageLightbox";
import "./ImageGenerationPanel.css";
import { t } from "../i18n";

const POLL_INTERVAL_MS = 5000;

export function ImageGenerationPanel(): JSX.Element {
  const [images, setImages] = useState<GeneratedImage[]>([]);
  const [error, setError] = useState("");
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [newIds, setNewIds] = useState<Set<number>>(new Set());
  const knownIds = useRef<Set<number> | null>(null);
  const [viewing, setViewing] = useState<GeneratedImage | null>(null);
  const viewingId: number | null = viewing?.id ?? null;
  const loadViewingImage = useCallback((): Promise<Blob> => {
    if (viewingId === null) {
      return Promise.reject(new Error("No image selected"));
    }
    return fetchGeneratedImageBlob(viewingId);
  }, [viewingId]);
  const closeViewer = useCallback((): void => setViewing(null), []);

  async function refresh(): Promise<void> {
    try {
      const fetched = await listGeneratedImages();
      if (knownIds.current !== null) {
        const previous = knownIds.current;
        setNewIds(new Set(fetched.filter((image) => !previous.has(image.id)).map((image) => image.id)));
      }
      knownIds.current = new Set(fetched.map((image) => image.id));
      setImages(fetched);
      setError("");
    } catch (err) {
      console.error("Failed to load generated images:", err);
      setError(t("Не удалось загрузить сгенерированные изображения."));
    }
  }

  usePolling(refresh, POLL_INTERVAL_MS);

  async function handleDelete(imageId: number): Promise<void> {
    setDeletingId(imageId);
    try {
      await deleteGeneratedImage(imageId);
      setImages((current) => current.filter((image) => image.id !== imageId));
      setViewing((current) => (current?.id === imageId ? null : current));
    } catch (err) {
      console.error("Failed to delete generated image:", err);
      setError(t("Не удалось удалить изображение."));
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="image-generation-panel">
      <div className="image-generation-panel__header">
        {images.length === 0 && !error ? (
          <p className="status-detail">{t("Пока ничего не сгенерировано.")}</p>
        ) : (
          <span />
        )}
        <button type="button" className="api-key-field__toggle" onClick={() => void refresh()}>
          {t("Обновить")}
        </button>
      </div>
      {error && <p className="status-error">{error}</p>}
      <div className="image-generation-panel__grid">
        {images.map((image) => (
          <div
            key={image.id}
            className={`image-generation-panel__card${newIds.has(image.id) ? " image-generation-panel__card--new" : ""}`}
          >
            <button
              type="button"
              className="image-generation-panel__open"
              onClick={() => setViewing(image)}
              aria-label={t("Открыть: {prompt}", { prompt: image.prompt })}
            >
              <img
                className="image-generation-panel__thumb"
                src={getGeneratedImageFileUrl(image.id)}
                alt={image.prompt}
              />
            </button>
            <p className="image-generation-panel__prompt" title={image.prompt}>
              {image.prompt}
            </p>
            <div className="row">
              <a
                className="image-generation-panel__download"
                href={getGeneratedImageFileUrl(image.id)}
                download={`nabve-${image.id}.png`}
              >
                {t("Скачать")}
              </a>
              <button
                type="button"
                onClick={() => void handleDelete(image.id)}
                disabled={deletingId === image.id}
              >
                {deletingId === image.id ? "…" : t("Удалить")}
              </button>
            </div>
          </div>
        ))}
      </div>
      {viewing !== null && (
        <ImageLightbox loadImage={loadViewingImage} alt={viewing.prompt} onClose={closeViewer} />
      )}
    </div>
  );
}
