import { CalmCloudBackground, CalmCloudDesign } from "./CalmCloudDesign";
import { ClownBackground, ClownDesign } from "./ClownDesign";
import { EyeBackground, EyeDesign } from "./EyeDesign";
import { GreenCloudBackground, GreenCloudDesign } from "./GreenCloudDesign";
import { PixelBackground, PixelDesign } from "./PixelDesign";
import { StandardDesign } from "./StandardDesign";
import { SunBackground, SunDesign } from "./SunDesign";
import type { DesignDefinition, DesignId } from "./types";
import { phrase } from "../i18n";

export const DEFAULT_DESIGN_ID: DesignId = "standard";

export const DESIGNS: DesignDefinition[] = [
  {
    id: "sun",
    name: phrase("Живое Солнце"),
    tagline: phrase("Дышит и разрастается от твоего голоса"),
    description:
      phrase("Настоящая маленькая звезда с гранулированной поверхностью и солнечными вспышками — корона расширяется пропорционально громкости голоса."),
    Component: SunDesign,
    Background: SunBackground,
  },
  {
    id: "clown",
    name: phrase("Клоун-Пищалка"),
    tagline: phrase("Нажми на нос — не удержишься"),
    description:
      phrase("Рыжий клоунский парик по бокам и красный нос по центру. Нажми на нос — он пискнет и на секунду взорвётся всеми цветами радуги."),
    Component: ClownDesign,
    Background: ClownBackground,
  },
  {
    id: "cloud_green",
    name: phrase("Изумрудный Пар"),
    tagline: phrase("Дух в бутылке, а не ассистент"),
    description: phrase("Зелёные испарения клубятся и поднимаются вверх, будто в лампе поселился джинн."),
    Component: GreenCloudDesign,
    Background: GreenCloudBackground,
  },
  {
    id: "pixel",
    name: phrase("Пиксельное Ядро"),
    tagline: phrase("Максимально плотная 8-битная мозаика"),
    description: phrase("Плотная сетка мерцающих пикселей без единого зазора — цифровой дух из старой аркады."),
    Component: PixelDesign,
    Background: PixelBackground,
  },
  {
    id: "eye",
    name: phrase("Всевидящее Око"),
    tagline: phrase("Анатомия без прикрас — и курсор под стать"),
    description:
      phrase("Реалистичный глаз с сосудами и радужкой, зрачок расширяется от громкости. Курсор превращается в отрубленную руку, а обод вокруг ока сплетён из нервных волокон."),
    Component: EyeDesign,
    Background: EyeBackground,
  },
  {
    id: "cloud_calm",
    name: phrase("Облако Спокойствия"),
    tagline: phrase("Тихая гавань для тех, кому не до фейерверков"),
    description: phrase("Мягкое пастельное облако, плавно покачивается и мерцает звёздочками. Реагирует едва заметно."),
    Component: CalmCloudDesign,
    Background: CalmCloudBackground,
  },
  {
    id: "standard",
    name: phrase("Классика"),
    tagline: phrase("Оригинальный HUD-шар"),
    description: phrase("Тот самый шар с кольцами и разверткой радара, с которого всё начиналось. Надёжно и без сюрпризов."),
    Component: StandardDesign,
  },
];

export function getDesign(id: DesignId): DesignDefinition {
  return DESIGNS.find((design) => design.id === id) ?? DESIGNS[DESIGNS.length - 1];
}
