import { defineConfig, devices } from "@playwright/test";

const PORT = 8123;

// The whole thing: the built web app, the real server and the real dataset. `npm run build` first.
export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  timeout: 40_000,
  reporter: "list",
  use: { baseURL: `http://localhost:${PORT}` },
  projects: [
    { name: "wide", use: { viewport: { width: 1440, height: 900 } } },
    { name: "phone", use: devices["Pixel 7"] },
  ],
  webServer: {
    command: `python -m uvicorn app.main:app --port ${PORT} --log-level warning`,
    cwd: "..",
    url: `http://localhost:${PORT}/healthz`,
    env: {
      DATABASE_URL: "sqlite+aiosqlite:///e2e.db",
      ORDER_SIM_SPEED: "60", // a minute of an order takes a second
      CHAT_MESSAGES_PER_MINUTE: "600", // all these users share one address
      GEMINI_API_KEY: "", // plain rules, so the same words always get the same answer
      GROQ_API_KEY: "",
      APP_URL: "", // no weather
    },
  },
});
