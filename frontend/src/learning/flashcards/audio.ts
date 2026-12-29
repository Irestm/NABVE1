import { getCardSpeech } from "../../api/flashcards";

let current: HTMLAudioElement | null = null;

export async function speakCard(cardId: number): Promise<void> {
  const speech = await getCardSpeech(cardId);
  current?.pause();
  current = new Audio(`data:${speech.mime};base64,${speech.audio_base64}`);
  await current.play();
}
