/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type Plugin } from "vite";

// In dev, serve the widget at the same path the built file uses, so the owner's
// embed code (http://localhost:5173/widget/drift-chat.js) works without a build.
function widgetDevPath(): Plugin {
  return {
    name: "drift-widget-dev-path",
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        if (req.url?.startsWith("/widget/drift-chat.js")) req.url = "/src/widget/drift-chat.ts";
        next();
      });
    },
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const api = env.API_PROXY_TARGET || "http://localhost:8000";
  return {
    plugins: [react(), widgetDevPath()],
    server: {
      port: 5173,
      // Same-site /api keeps the owner's session cookie first-party. changeOrigin stays
      // off so the backend sees this host and its cross-site check passes.
      proxy: { "/api": { target: api, changeOrigin: false } },
    },
    preview: { port: 4173, proxy: { "/api": { target: api, changeOrigin: false } } },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["src/test/setup.ts"],
      css: false,
    },
  };
});
