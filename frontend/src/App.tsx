import { useEffect, useState } from "react";
import { BoardGameImageModal } from "./components/BoardGameImageModal";
import { BoardGamesPanel } from "./components/BoardGamesPanel";
import { CodeAnalysisPanel } from "./components/CodeAnalysisPanel";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { CommandPanel } from "./components/CommandPanel";
import { FitnessChatWidget } from "./components/FitnessChatWidget";
import { FitnessGoalsSection } from "./components/FitnessGoalsSection";
import { FitnessMealDiary } from "./components/FitnessMealDiary";
import { FitnessMeasurementsSection } from "./components/FitnessMeasurementsSection";
import { FitnessPanel } from "./components/FitnessPanel";
import { FitnessProgressPhotoGallery } from "./components/FitnessProgressPhotoGallery";
import { ImageGenerationPanel } from "./components/ImageGenerationPanel";
import { IntegrationsPanel } from "./components/IntegrationsPanel";
import { ProvidersPanel } from "./components/ProvidersPanel";
import { GestureInfo } from "./components/GestureInfo";
import { LanQrPanel } from "./components/LanQrPanel";
import { HelpCenter } from "./components/HelpCenter";
import { MessagingPanel } from "./components/MessagingPanel";
import { PlannerView } from "./components/PlannerView";
import { PluginSuggestions } from "./components/PluginSuggestions";
import { Sidebar } from "./components/Sidebar";
import { TextChat } from "./components/TextChat";
import { TextEditingPanel } from "./components/TextEditingPanel";
import { VoiceRecorder } from "./components/VoiceRecorder";
import { VoiceWaveform } from "./components/VoiceWaveform";
import { getStatus } from "./api/client";
import { AssistantAvatar } from "./design/AssistantAvatar";
import { useColorScheme } from "./design/colorScheme";
import { DEFAULT_DESIGN_ID, getDesign, isDesignId } from "./design/registry";
import { ThemeBackdrop } from "./design/ThemeBackdrop";
import type { DesignId } from "./design/types";
import { usePageActivityClasses } from "./hooks/usePageActive";
import { usePolling } from "./hooks/usePolling";
import { isElectron } from "./platform/electronAdapter";
import type { AssistantState } from "./types";
import "./theme.css";
import "./App.css";
import "./pageActivity.css";
import "./design/saas.css";
import "./design/themes.css";
import { phrase, serverText, t, useInterfaceLanguage } from "./i18n";
import { LearningPage } from "./learning/LearningPage";
import { FeatureCard } from "./quickPanel/FeatureCard";
import { QuickPanelProvider } from "./quickPanel/QuickPanelProvider";
import { CARDS } from "./quickPanel/catalog";
import type { Page } from "./quickPanel/catalog";
import { TeleprompterPage } from "./teleprompter/TeleprompterPage";
import type { Phrase } from "./i18n";

const STATUS_POLL_INTERVAL_MS = 1500;
const IDLE_STATES: ReadonlySet<AssistantState> = new Set<AssistantState>(["idle", "background_listening", "paused"]);

const DESIGN_STORAGE_KEY = "assistantDesign.v2";

function readStoredDesign(): DesignId {
  try {
    const stored = window.localStorage.getItem(DESIGN_STORAGE_KEY);
    return stored !== null && isDesignId(stored) ? stored : DEFAULT_DESIGN_ID;
  } catch (error) {
    console.error("Failed to read the stored design from localStorage:", error);
    return DEFAULT_DESIGN_ID;
  }
}

const STATE_LABELS: Record<AssistantState, Phrase> = {
  idle: phrase("Ожидание"),
  background_listening: phrase("Жду «привет»"),
  listening: phrase("Слушаю"),
  processing: phrase("Обработка"),
  thinking: phrase("Думаю"),
  speaking: phrase("Говорю"),
  error: phrase("Ошибка"),
  paused: phrase("На паузе"),
  onboarding: phrase("Знакомимся"),
  critical_reminder: phrase("Критическое напоминание"),
  discussion: phrase("Дискуссия"),
};

const MODULE_CONTEXT_LABELS: Record<string, Phrase> = {
  fitness: phrase("Режим: Фитнес"),
};

export function App(): JSX.Element {
  useInterfaceLanguage();
  const [activePage, setActivePage] = useState<Page>("assistant");
  const [assistantState, setAssistantState] = useState<AssistantState>("idle");
  const [detail, setDetail] = useState<string>("");
  const [activeModuleContext, setActiveModuleContext] = useState<string | null>(null);
  const [gestureModeActive, setGestureModeActive] = useState(false);
  const [connectionError, setConnectionError] = useState<string>("");
  const [voiceRecording, setVoiceRecording] = useState(false);
  const [voiceSpeaking, setVoiceSpeaking] = useState(false);
  const [designId, setDesignId] = useState<DesignId>(readStoredDesign);
  const [colorScheme, setColorScheme] = useColorScheme(getDesign(designId).colorScheme);

  useEffect(() => {
    document.documentElement.setAttribute("data-assistant-theme", designId);
    return () => document.documentElement.removeAttribute("data-assistant-theme");
  }, [designId]);

  function handleDesignChange(id: DesignId): void {
    setDesignId(id);
    try {
      window.localStorage.setItem(DESIGN_STORAGE_KEY, id);
    } catch (error) {
      console.error("Failed to persist the selected design to localStorage:", error);
    }
  }

  const displayState: AssistantState = voiceRecording
    ? "listening"
    : voiceSpeaking
      ? "speaking"
      : assistantState;

  usePageActivityClasses(IDLE_STATES.has(displayState));

  async function pollStatus(): Promise<void> {
    try {
      const status = await getStatus();
      setAssistantState(status.state);
      setDetail(status.detail);
      setActiveModuleContext(status.active_module_context);
      setGestureModeActive(status.gesture_mode_active);
      setConnectionError("");
    } catch (error) {
      console.error("Failed to poll /api/status:", error);
      setConnectionError(t("Нет связи с ядром ассистента"));
    }
  }

  usePolling(pollStatus, STATUS_POLL_INTERVAL_MS);

  return (
    <QuickPanelProvider onNavigate={setActivePage}>
      <ThemeBackdrop state={displayState} designId={designId} />
      <BoardGameImageModal />
      <HelpCenter />
      <div className="app-shell">
        <Sidebar
          activePage={activePage}
          designId={designId}
          onDesignChange={handleDesignChange}
          colorScheme={colorScheme}
          onColorSchemeChange={setColorScheme}
        />

        <div className="app-main">
          <div className="app-shell__stage">
            <AssistantAvatar state={displayState} designId={designId} />
            <div className="app-shell__waveforms">
              <VoiceWaveform mode="listening" active={displayState === "listening"} />
              <VoiceWaveform mode="speaking" active={displayState === "speaking"} />
            </div>
            <div className="app-shell__state-label">{t(STATE_LABELS[displayState])}</div>
            {activeModuleContext && MODULE_CONTEXT_LABELS[activeModuleContext] && (
              <div className="app-shell__module-context">{t(MODULE_CONTEXT_LABELS[activeModuleContext])}</div>
            )}
            {gestureModeActive && (
              <div className="app-shell__module-context">{t("✋ Режим жестов")}</div>
            )}
            {detail && <p className="status-detail">{serverText(detail)}</p>}
            {connectionError && <p className="status-error">{connectionError}</p>}
          </div>

          {activePage === "assistant" ? (
            <div key="assistant" className="app-page">
              <ErrorBoundary label={t("Ассистент")}>
                <MessagingPanel />

                <VoiceRecorder
                  onRecordingChange={setVoiceRecording}
                  onSpeakingChange={setVoiceSpeaking}
                  assistantState={assistantState}
                  detail={serverText(detail)}
                />

                <FeatureCard feature={CARDS.textChat} defaultOpen>
                  <TextChat />
                </FeatureCard>

                <FeatureCard feature={CARDS.textEditing}>
                  <TextEditingPanel />
                </FeatureCard>

                <FeatureCard feature={CARDS.codeAnalysis}>
                  <CodeAnalysisPanel />
                </FeatureCard>

                <FeatureCard feature={CARDS.planner}>
                  <PlannerView />
                </FeatureCard>

                <FeatureCard feature={CARDS.images}>
                  <ImageGenerationPanel />
                </FeatureCard>

                <FeatureCard feature={CARDS.games} contains="game:">
                  <BoardGamesPanel />
                </FeatureCard>

                {isElectron() && (
                  <FeatureCard feature={CARDS.phone}>
                    <LanQrPanel />
                  </FeatureCard>
                )}

                <FeatureCard feature={CARDS.gestureGuide}>
                  <GestureInfo />
                </FeatureCard>

                <PluginSuggestions />
              </ErrorBoundary>
            </div>
          ) : activePage === "commands" ? (
            <div key="commands" className="app-page">
              <ErrorBoundary label={t("Системные команды")}>
                <CommandPanel />
              </ErrorBoundary>
            </div>
          ) : activePage === "fitness" ? (
            <div key="fitness" className="app-page">
              <ErrorBoundary label={t("Фитнес")}>
                <FeatureCard feature={CARDS.profile} defaultOpen>
                  <FitnessPanel />
                </FeatureCard>

                <FeatureCard feature={CARDS.measurements}>
                  <FitnessMeasurementsSection />
                </FeatureCard>

                <FeatureCard feature={CARDS.goals}>
                  <FitnessGoalsSection />
                </FeatureCard>

                <FeatureCard feature={CARDS.meals}>
                  <FitnessMealDiary />
                </FeatureCard>

                <FeatureCard feature={CARDS.photos}>
                  <FitnessProgressPhotoGallery />
                </FeatureCard>

                <FeatureCard feature={CARDS.fitnessChat}>
                  <FitnessChatWidget />
                </FeatureCard>
              </ErrorBoundary>
            </div>
          ) : activePage === "learning" ? (
            <div key="learning" className="app-page">
              <ErrorBoundary label={t("Обучение")}>
                <LearningPage />
              </ErrorBoundary>
            </div>
          ) : activePage === "teleprompter" ? (
            <div key="teleprompter" className="app-page">
              <ErrorBoundary label={t("Суфлёр")}>
                <TeleprompterPage />
              </ErrorBoundary>
            </div>
          ) : activePage === "providers" ? (
            <div key="providers" className="app-page">
              <ErrorBoundary label={t("Провайдеры ИИ")}>
                <ProvidersPanel />
              </ErrorBoundary>
            </div>
          ) : (
            <div key="integrations" className="app-page">
              <ErrorBoundary label={t("Интеграции")}>
                <IntegrationsPanel />
              </ErrorBoundary>
            </div>
          )}
        </div>
      </div>
    </QuickPanelProvider>
  );
}
