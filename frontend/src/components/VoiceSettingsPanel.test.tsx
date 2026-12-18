import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { VoiceOptionsResponse } from "../types";
import { VoiceSettingsPanel } from "./VoiceSettingsPanel";

const OPTIONS: VoiceOptionsResponse = {
  voices: [
    { speaker: "aidar", label: "Айдар", gender: "male" },
    { speaker: "random", label: "Случайный", gender: "other" },
  ],
  selected: "aidar",
};

describe("VoiceSettingsPanel", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("labels a voice that is neither male nor female", async () => {
    vi.stubGlobal("fetch", (input: string) =>
      Promise.resolve(
        new Response(JSON.stringify(input.endsWith("/api/voice/voices") ? OPTIONS : { result: null }), {
          status: input.endsWith("/api/voice/tuning") ? 503 : 200,
        }),
      ),
    );
    render(<VoiceSettingsPanel />);

    expect(await screen.findByText("Случайный")).toBeTruthy();
    expect(screen.getByText("любой")).toBeTruthy();
  });
});
