import type { ReactNode } from "react";
import {
  SiBlender,
  SiBlenderHex,
  SiFigma,
  SiFigmaHex,
  SiGithub,
  SiSpotify,
  SiSpotifyHex,
  SiTelegram,
  SiTelegramHex,
  SiWordpress,
  SiWordpressHex,
  SiYoutube,
  SiYoutubeHex,
} from "@icons-pack/react-simple-icons";
import {
  Activity,
  BatteryCharging,
  Bomb,
  Briefcase,
  CalendarDays,
  Camera,
  Code2,
  Cpu,
  Crown,
  Dumbbell,
  Edit3,
  FileText,
  Gamepad2,
  Globe,
  GraduationCap,
  Hand,
  Image as ImageIcon,
  Layers,
  ListChecks,
  MessageCircle,
  Mic,
  Palette,
  Plug,
  QrCode,
  Ruler,
  ScrollText,
  Smile,
  Target,
  Terminal,
  TriangleAlert,
  User,
  Utensils,
  Volume2,
  Watch,
} from "lucide-react";
import type { StoredPin } from "../api/quickPanel";
import { CheckersIcon } from "../components/CheckersIcon";
import { SolitaireIcon } from "../components/SolitaireIcon";
import { ACCENT_VARS } from "../components/accents";
import type { Accent } from "../components/accents";
import { COMMAND_ICONS } from "../components/commandIcons";
import { phrase, serverText, show, t } from "../i18n";
import type { Phrase } from "../i18n";
import type { CustomCommand } from "../types";

export type Page = "assistant" | "commands" | "fitness" | "learning" | "teleprompter" | "integrations" | "providers";
export type PinKind = "page" | "card" | "game" | "tool" | "command" | "integration" | "set" | "script" | "settings" | "custom" | "training";
export type SettingsTab = "design" | "profile" | "voice" | "personality" | "power" | "code" | "diagnostics";
type Icon = (props: { size?: number }) => ReactNode;

export interface Feature {
  id: string;
  page: Page | null;
  title: Phrase | string;
  Icon: Icon;
  color: string;
  desktopOnly?: boolean;
}

const MAX_TITLE = 200;
const GITHUB_COLOR = "#8b949e";
const OFFICE_COLOR = "#2b7de9";

function feature(id: string, page: Page | null, title: Phrase | string, Icon: Icon, accent: Accent): Feature {
  return { id, page, title, Icon, color: ACCENT_VARS[accent] };
}

function integration(id: string, title: Phrase | string, Icon: Icon, color: string): Feature {
  return { id: `integration:${id}`, page: "integrations", title, Icon, color };
}

export const PAGES: Feature[] = [
  feature("page:assistant", "assistant", phrase("Ассистент"), MessageCircle, "blue"),
  feature("page:commands", "commands", phrase("Системные команды"), Terminal, "purple"),
  feature("page:fitness", "fitness", phrase("Фитнес"), Dumbbell, "green"),
  feature("page:learning", "learning", phrase("Обучение"), GraduationCap, "blue"),
  feature("page:teleprompter", "teleprompter", phrase("Суфлёр"), ScrollText, "purple"),
  feature("page:integrations", "integrations", phrase("Интеграции"), Plug, "red"),
  feature("page:providers", "providers", phrase("Провайдеры ИИ"), Cpu, "amber"),
];

export const CARDS = {
  textChat: feature("card:text_chat", "assistant", phrase("Текстовый ввод"), MessageCircle, "blue"),
  textEditing: feature("card:text_editing", "assistant", phrase("Редактирование текста"), Edit3, "purple"),
  codeAnalysis: feature("card:code_analysis", "assistant", phrase("Анализ кода"), Code2, "blue"),
  planner: feature("card:planner", "assistant", phrase("Планировщик"), CalendarDays, "amber"),
  images: feature("card:images", "assistant", phrase("Генерация изображений"), ImageIcon, "green"),
  games: feature("card:games", "assistant", phrase("Настольные игры"), Gamepad2, "red"),
  phone: { ...feature("card:phone", "assistant", phrase("Подключить телефон"), QrCode, "cyan"), desktopOnly: true },
  gestureGuide: feature("card:gesture_guide", "assistant", phrase("Управление жестами"), Hand, "green"),
  profile: feature("card:fitness_profile", "fitness", phrase("Профиль"), User, "green"),
  measurements: feature("card:fitness_measurements", "fitness", phrase("Замеры"), Ruler, "blue"),
  goals: feature("card:fitness_goals", "fitness", phrase("Цели"), Target, "purple"),
  meals: feature("card:fitness_meals", "fitness", phrase("Дневник питания"), Utensils, "amber"),
  photos: feature("card:fitness_photos", "fitness", phrase("Прогресс-фото"), Camera, "red"),
  fitnessChat: feature("card:fitness_chat", "fitness", phrase("Чат с помощником"), MessageCircle, "cyan"),
} satisfies Record<string, Feature>;

export const GAMES: Feature[] = [
  feature("game:chess", "assistant", phrase("Шахматы"), Crown, "amber"),
  feature("game:checkers", "assistant", phrase("Шашки"), CheckersIcon, "red"),
  feature("game:solitaire", "assistant", phrase("Пасьянс"), SolitaireIcon, "green"),
  feature("game:minesweeper", "assistant", phrase("Сапёр"), Bomb, "red"),
];

export const TOOLS = {
  stopwatch: feature("tool:stopwatch", "commands", phrase("Секундомер"), Watch, "purple"),
  gestures: feature("tool:gestures", "commands", phrase("Режим жестов"), Hand, "green"),
} satisfies Record<string, Feature>;

export const INTEGRATIONS: Feature[] = [
  integration("wordpress", "WordPress", SiWordpress, SiWordpressHex),
  integration("figma", "Figma", SiFigma, SiFigmaHex),
  integration("blender", "Blender", SiBlender, SiBlenderHex),
  integration("youtube", "YouTube", SiYoutube, SiYoutubeHex),
  integration("spotify", "Spotify", SiSpotify, SiSpotifyHex),
  integration("github", "GitHub", SiGithub, GITHUB_COLOR),
  integration("telegram", "Telegram", SiTelegram, SiTelegramHex),
  integration("ai_sessions", phrase("ИИ через браузер"), Globe, ACCENT_VARS.blue),
  integration("office", phrase("Офисный пакет"), Briefcase, OFFICE_COLOR),
];

export const PROBLEM_WORDS: Feature = feature("set:0", "learning", phrase("Проблемные слова"), TriangleAlert, "red");

export const GENERAL_TRAINING: Feature = feature("training:general", "learning", phrase("Проверить все слова"), ListChecks, "green");

export const SETTINGS: Record<SettingsTab, Feature> = {
  design: feature("settings:design", null, phrase("Дизайн"), Palette, "purple"),
  profile: feature("settings:profile", null, phrase("Профиль"), User, "blue"),
  voice: feature("settings:voice", null, phrase("Голос"), Volume2, "green"),
  personality: feature("settings:personality", null, phrase("Личность"), Smile, "amber"),
  power: feature("settings:power", null, phrase("Питание"), BatteryCharging, "green"),
  code: feature("settings:code", null, phrase("Генерация кода"), Code2, "blue"),
  diagnostics: feature("settings:diagnostics", null, phrase("Диагностика"), Activity, "red"),
};

export function isSettingsTab(key: string): key is SettingsTab {
  return Object.hasOwn(SETTINGS, key);
}

const FEATURES: ReadonlyMap<string, Feature> = new Map(
  [
    ...PAGES,
    ...Object.values(CARDS),
    ...GAMES,
    ...Object.values(TOOLS),
    ...INTEGRATIONS,
    PROBLEM_WORDS,
    GENERAL_TRAINING,
    ...Object.values(SETTINGS),
  ].map((item) => [item.id, item]),
);

const DYNAMIC_KINDS: Partial<Record<PinKind, { page: Page | null; Icon: Icon; accent: Accent }>> = {
  command: { page: "commands", Icon: Terminal, accent: "purple" },
  set: { page: "learning", Icon: Layers, accent: "blue" },
  script: { page: "teleprompter", Icon: FileText, accent: "purple" },
  custom: { page: null, Icon: Mic, accent: "cyan" },
};

export function kindOf(id: string): PinKind {
  return id.slice(0, id.indexOf(":")) as PinKind;
}

export function keyOf(id: string): string {
  return id.slice(id.indexOf(":") + 1);
}

export function resolveFeature(pin: StoredPin): Feature | null {
  const known = FEATURES.get(pin.id);
  if (known) {
    return known;
  }
  const kind = DYNAMIC_KINDS[kindOf(pin.id)];
  return kind
    ? {
        id: pin.id,
        page: kind.page,
        title: pin.title,
        Icon: (pin.icon && COMMAND_ICONS[pin.icon]) || kind.Icon,
        color: ACCENT_VARS[kind.accent],
      }
    : null;
}

export function pageOf(id: string): Page | null {
  return resolveFeature({ id, title: "", icon: null })?.page ?? (kindOf(id) === "game" ? CARDS.games.page : null);
}

export function featureTitle(item: Feature): string {
  if (kindOf(item.id) === "settings") {
    return t("{title} · настройки", { title: show(item.title) });
  }
  return kindOf(item.id) === "command" ? serverText(show(item.title)) : show(item.title);
}

export function toPin(item: Feature): StoredPin {
  return { id: item.id, title: typeof item.title === "string" ? item.title : item.title.key, icon: null };
}

export function customPin(command: CustomCommand): StoredPin {
  return { id: `custom:${command.id}`, title: [...command.trigger_phrase].slice(0, MAX_TITLE).join(""), icon: null };
}
