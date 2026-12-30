import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 },
  server: {
    // `npm run dev` uses the API from `docker compose up`. The address must stay the same so the
    // API recognizes the organization.
    proxy: { "/api": { target: "http://localhost:8080", changeOrigin: false } },
  },
  test: {
    environment: "jsdom",
    environmentOptions: { jsdom: { url: "http://example.localhost" } },
    setupFiles: "tests/setup.ts",
  },
});
