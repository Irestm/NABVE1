import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import "./ImageLightbox.css";
import { t } from "../i18n";

export interface ImageLightboxProps {
  loadImage: () => Promise<Blob>;
  alt: string;
  onClose: () => void;
}

export function ImageLightbox({ loadImage, alt, onClose }: ImageLightboxProps): JSX.Element {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState<boolean>(false);

  useEffect(() => {
    let cancelled: boolean = false;
    let createdUrl: string | null = null;
    loadImage()
      .then((blob: Blob) => {
        if (cancelled) {
          return;
        }
        createdUrl = URL.createObjectURL(blob);
        setObjectUrl(createdUrl);
      })
      .catch((error: unknown) => {
        console.error("Failed to load image for the lightbox:", error);
        if (!cancelled) {
          setFailed(true);
        }
      });
    return () => {
      cancelled = true;
      if (createdUrl !== null) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [loadImage]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  return createPortal(
    <div className="image-lightbox">
      <div className="image-lightbox__backdrop" onClick={onClose} />
      <div className="image-lightbox__panel" role="dialog" aria-modal="true" aria-label={alt}>
        <button type="button" className="image-lightbox__close" onClick={onClose} aria-label={t("Закрыть")}>
          ✕
        </button>
        {objectUrl !== null && <img className="image-lightbox__image" src={objectUrl} alt={alt} />}
        {objectUrl === null && !failed && <p className="status-detail">{t("Загрузка…")}</p>}
        {failed && <p className="status-error">{t("Не удалось открыть изображение.")}</p>}
      </div>
    </div>,
    document.body,
  );
}
