import { defineConfig, HtmlTagDescriptor, Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { PRODUCTION_CONTENT_SECURITY_POLICY } from "./src/security/contentSecurityPolicy";

function contentSecurityPolicyPlugin(policy: string): Plugin {
  return {
    name: "nabve1-content-security-policy",
    apply: "build",
    transformIndexHtml(): HtmlTagDescriptor[] {
      return [
        {
          tag: "meta",
          attrs: { "http-equiv": "Content-Security-Policy", content: policy },
          injectTo: "head-prepend",
        },
      ];
    },
  };
}

export default defineConfig({
  plugins: [react(), contentSecurityPolicyPlugin(PRODUCTION_CONTENT_SECURITY_POLICY)],
  base: "./",
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8756",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
  },
});
