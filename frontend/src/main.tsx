import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { PrompterWindow, readPrompterParams } from "./teleprompter/PrompterWindow";
import "@fontsource/fraunces/500.css";
import "@fontsource/fraunces/600.css";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";

const container = document.getElementById("root");
if (!container) {
  throw new Error("Root container not found");
}

const prompter = readPrompterParams(window.location.search);

createRoot(container).render(
  <StrictMode>
    {prompter ? <PrompterWindow {...prompter} /> : <App />}
  </StrictMode>,
);
