import { defineConfig, devices } from "@playwright/test";

// Por defecto usa la app ya levantada (docker compose). Con E2E_START=1 levanta backend y frontend (CI).
const start = Boolean(process.env.E2E_START);

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 180_000,
  expect: { timeout: 90_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: process.env.E2E_URL ?? "http://localhost:5173", viewport: { width: 1440, height: 900 }, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } }],
  webServer: start ? [
    { command: "python -m uvicorn app.main:app --port 8000", cwd: "../backend", url: "http://localhost:8000/api/v1/crops", timeout: 120_000 },
    { command: "npx vite --port 5173", url: "http://localhost:5173", timeout: 120_000, env: { VITE_API_URL: "http://localhost:8000" } },
  ] : undefined,
});
