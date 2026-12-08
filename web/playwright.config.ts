import { defineConfig } from "@playwright/test";

// End-to-end smoke test against a running stack: the web app on E2E_BASE_URL (default
// http://localhost:3000) and the API behind it with `seed_demo` data and the mock M-Pesa.
export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:3000",
    trace: "retain-on-failure",
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
});
