import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
export default defineConfig({
  // Windows workspace aliases must resolve to the same root as module paths.
  root: realpathSync(fileURLToPath(new URL(".", import.meta.url))),
  plugins: [react()],
  base: "./",
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8765" } },
  build: { chunkSizeWarningLimit: 800 },
});
