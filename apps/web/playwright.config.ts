import { defineConfig, devices } from "@playwright/test";

const webPort = 3000;
const apiPort = 8000;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: "on-first-retry",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        "mkdir -p .tmp/e2e-storage && rm -f .tmp/e2e.sqlite && rm -rf .tmp/e2e-storage && mkdir -p .tmp/e2e-storage && export PYTHONPATH=\"$(pwd)/.pydeps${PYTHONPATH:+:$PYTHONPATH}\" && CORTEX_MODE=demo CORTEX_AGENT_HARNESS=1 CORTEX_DATABASE_URL=sqlite:///$(pwd)/.tmp/e2e.sqlite CORTEX_DATA_STORAGE_PATH=$(pwd)/.tmp/e2e-storage python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000",
      url: `http://127.0.0.1:${apiPort}/api/v1/health`,
      reuseExistingServer: !process.env.CI,
      cwd: "../..",
    },
    {
      command: "npm run dev -- --port 3000 --hostname 127.0.0.1",
      url: `http://127.0.0.1:${webPort}`,
      reuseExistingServer: !process.env.CI,
      env: {
        API_INTERNAL_URL: `http://127.0.0.1:${apiPort}`,
      },
    },
  ],
});
