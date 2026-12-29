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
  MessageCircle,
  Plug,
  QrCode,
  Ruler,
  ScrollText,
  Target,
  Terminal,
  TriangleAlert,
  User,
  Utensils,
  Watch,
} from "lucide-react";
import type { StoredPin } from "../api/quickPanel";
import { CheckersIcon } from "../components/CheckersIcon";
import { SolitaireIcon } from "../components/SolitaireIcon";
import { ACCENT_VARS } from "../components/accents";
import type { Accent } from "../components/accents";
import { COMMAND_ICONS } from "../components/commandIcons";
import { phrase, serverText, show } from "../i18n";
import type { Phrase } from "../i18n";

export type Page = "assistant" | "commands" | "fitness" | "learning" | "teleprompter" | "integrations" | "providers";
export type PinKind = "page" | "card" | "game" | "tool" | "command" | "integration" | "set" | "script";
type Icon = (props: { size?: number }) => ReactNode;

export interface Feature {
  id: string;
  page: Page;
  title: Phrase | string;
  Icon: Icon;
  color: string;
  desktopOnly?: boolean;
}

const GITHUB_COLOR = "#8b949e";
const OFFICE_COLOR = "#2b7de9";

function feature(id: string, page: Page, title: Phrase | string, Icon: Icon, accent: Accent): Feature {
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

const FEATURES: ReadonlyMap<string, Feature> = new Map(
  [
    ...PAGES,
    ...Object.values(CARDS),
    ...GAMES,
    ...Object.values(TOOLS),
    ...INTEGRATIONS,
    PROBLEM_WORDS,
  ].map((item) => [item.id, item]),
);

const DYNAMIC_KINDS: Partial<Record<PinKind, { page: Page; Icon: Icon; accent: Accent }>> = {
  command: { page: "commands", Icon: Terminal, accent: "purple" },
  set: { page: "learning", Icon: Layers, accent: "blue" },
  script: { page: "teleprompter", Icon: FileText, accent: "purple" },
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
  return kindOf(item.id) === "command" ? serverText(show(item.title)) : show(item.title);
}

export function toPin(item: Feature): StoredPin {
  return { id: item.id, title: typeof item.title === "string" ? item.title : item.title.key, icon: null };
}
