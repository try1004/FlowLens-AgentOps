import { resolve } from "path";

import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      "@": resolve(__dirname, "src"),
    },
  },
  test: {
    projects: [
      {
        extends: true,
        test: {
          environment: "node",
          include: ["tests/unit/**/*.test.ts"],
          name: "unit",
          setupFiles: ["./tests/unit/setup.ts"],
        },
      },
      {
        extends: true,
        test: {
          environment: "jsdom",
          include: ["tests/unit/components/**/*.test.tsx"],
          name: "components",
          setupFiles: ["./tests/unit/setup.ts"],
        },
      },
    ],
  },
});
