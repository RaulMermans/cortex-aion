import { defineConfig, devices } from "@playwright/test";

// The public demonstration profile, on its own ports so it can run beside the private suite.
export default defineConfig({
  testDir: "./e2e-demo",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: "http://127.0.0.1:3100", trace: "on-first-retry" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "CORTEX_MODE=demo CORTEX_PUBLIC_DEMO=1 python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8100",
      url: "http://127.0.0.1:8100/api/v1/health",
      cwd: "../..",
    },
    {
      command: "npm run dev -- --port 3100 --hostname 127.0.0.1",
      url: "http://127.0.0.1:3100",
      env: { API_INTERNAL_URL: "http://127.0.0.1:8100" },
    },
  ],
});
