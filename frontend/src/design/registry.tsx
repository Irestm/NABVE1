import { CalmCloudDesign } from "./CalmCloudDesign";
import { CloudBackdrop } from "./CloudBackdrop";
import { PixelDesign } from "./PixelDesign";
import { StandardDesign } from "./StandardDesign";
import { SunDesign } from "./SunDesign";
import { SunRaysBackdrop } from "./SunRaysBackdrop";
import type { DesignDefinition, DesignId } from "./types";
import { phrase } from "../i18n";

export const DEFAULT_DESIGN_ID: DesignId = "saas";

export const DESIGNS: DesignDefinition[] = [
  {
    id: "saas",
    name: phrase("Студия"),
    tagline: phrase("Базовое ядро в строгом интерфейсе"),
    description: phrase("Тот самый шар с кольцами в спокойном рабочем интерфейсе: нейтральные цвета и один акцент."),
    Component: StandardDesign,
  },
  {
    id: "sun",
    name: phrase("Живое Солнце"),
    tagline: phrase("Тёплое солнце с живыми лучами"),
    description:
      phrase("Настоящая маленькая звезда с гранулированной поверхностью и солнечными вспышками — корона расширяется пропорционально громкости голоса."),
    Component: SunDesign,
    Background: SunRaysBackdrop,
  },
  {
    id: "pixel",
    name: phrase("Пиксельное Ядро"),
    tagline: phrase("Максимально плотная 8-битная мозаика"),
    description: phrase("Плотная сетка мерцающих пикселей без единого зазора — цифровой дух из старой аркады."),
    Component: PixelDesign,
  },
  {
    id: "cloud_calm",
    name: phrase("Облако Спокойствия"),
    tagline: phrase("Тихая гавань для тех, кому не до фейерверков"),
    description: phrase("Мягкое пастельное облако, а за интерфейсом медленно плывут облака."),
    Component: CalmCloudDesign,
    Background: CloudBackdrop,
  },
];

export function getDesign(id: DesignId): DesignDefinition {
  return DESIGNS.find((design) => design.id === id) ?? DESIGNS[0];
}

export function isDesignId(value: string): value is DesignId {
  return DESIGNS.some((design) => design.id === value);
}
