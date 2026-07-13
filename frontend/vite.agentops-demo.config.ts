import { resolve } from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  root: resolve(__dirname, "agentops-demo"),
  base: process.env.VITE_BASE_PATH ?? "/",
  resolve: {
    alias: {
      "@": resolve(__dirname, "src"),
    },
  },
  plugins: [react()],
  build: {
    outDir: resolve(__dirname, "dist-agentops-demo"),
    emptyOutDir: true,
  },
});
